import os
import cv2
import numpy as np
import csv
import time
from math import hypot
import zxingcpp

# ============================================================
# CALIBRATION SYSTEM
# (adapted from Clayton Darwin's camruler config-mode idea)
#
# Instead of a fixed PIXELS_PER_CM constant, you calibrate once
# per camera setup by pressing 'c', clicking two points a known
# real-world distance apart (e.g. a ruler/tape held in frame),
# then typing that distance in the terminal. The result is saved
# to camruler_cal.csv and auto-loaded on every future run, so you
# only redo it when you switch cameras (laptop cam -> Pi cam etc).
# ============================================================

CALFILE = "camruler_cal.csv"

def load_calibration():
    if os.path.isfile(CALFILE):
        with open(CALFILE) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    try:
                        return float(line)
                    except ValueError:
                        pass
    return None

def save_calibration(px_per_cm):
    with open(CALFILE, 'w') as f:
        f.write(f"{px_per_cm}\n")

def distance(x1, y1, x2, y2):
    return hypot(x1 - x2, y1 - y2)

# fallback ONLY used before the first-ever calibration is done
DEFAULT_PIXELS_PER_CM = 15.0
pixels_per_cm = load_calibration() or DEFAULT_PIXELS_PER_CM

# ----------------------------
# Config (calibration) mode state
# ----------------------------
config_mode = False
cal_click_1 = None
cal_click_2 = None

def mouse_event(event, x, y, flags, param):
    global cal_click_1, cal_click_2, config_mode, pixels_per_cm

    if not config_mode:
        return

    # left click
    if event == cv2.EVENT_LBUTTONDOWN:
        if cal_click_1 is None:
            cal_click_1 = (x, y)
            print("CONFIG: first point set. Click the second point.")
        elif cal_click_2 is None:
            cal_click_2 = (x, y)
            pixel_dist = distance(cal_click_1[0], cal_click_1[1],
                                   cal_click_2[0], cal_click_2[1])
            try:
                real_cm = float(input("CONFIG: enter the real-world distance between your two clicks, in cm: "))
                pixels_per_cm = pixel_dist / real_cm
                save_calibration(pixels_per_cm)
                print(f"CONFIG: calibrated at {pixels_per_cm:.2f} px/cm and saved to {CALFILE}")
            except ValueError:
                print("CONFIG: invalid number, calibration cancelled.")
            # reset for next time
            config_mode = False
            cal_click_1 = None
            cal_click_2 = None

# ----------------------------
# Live-adjustable detection parameters
# (this is the "T = THRESHOLD", "T = GAUSS BLUR", "R = ROTATE" from camruler)
# ----------------------------
canny_thresh1 = 50
canny_thresh2 = 150
gauss_blur = 5          # must stay odd
rotate_180 = False

# how many pixels to pad outward when masking the QR region --
# fixes the QR's own antialiased/blurred edge pixels surviving
# past the exact polygon and still getting picked up as "the box"
QR_MASK_PAD_PX = 15

# toggle to visualize the QR mask region in blue on-screen (debug aid)
show_qr_mask_debug = True

# ----------------------------
# Bounding-box smoothing (stops the box from "flinching" frame to frame)
# Each frame nudges toward the newly detected rect instead of snapping to it.
# smooth_alpha: lower = smoother/slower to react, higher = snappier/more jitter
# ----------------------------
smooth_alpha = 0.25
smoothed_rect = None   # (center(x,y), (w,h), angle) -- persists across frames
MIN_BOX_AREA_PX = 15000  # raised from 5000: filters out background clutter contours

# ----------------------------
# Load Parcel Database
# ----------------------------
parcel_database = {}
with open("parcels.csv", "r") as file:
    reader = csv.DictReader(file)
    for row in reader:
        parcel_database[row["Parcel_ID"]] = {"Status": row["Status"], "Weight": float(row["Weight"])}

# ----------------------------
# Open Camera
# ----------------------------
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
scan_interval = 3
last_scan_time = 0

framename = "Smart Delivery Box"
cv2.namedWindow(framename)
cv2.setMouseCallback(framename, mouse_event)

print("Smart Delivery Box Started...")
print("Press 'c' to calibrate (do this once per camera setup)")
print("Press 'r' to rotate 180, '[' ']' to adjust blur, '-' '=' to adjust threshold")
print("Press 'd' to toggle QR-mask debug outline")
print("Press 'q' to Exit")

while True:
    ret, frame = cap.read()
    if not ret:
        print("[WARN] Frame grab failed, retrying...")
        time.sleep(0.1)
        continue

    if rotate_180:
        frame = cv2.rotate(frame, cv2.ROTATE_180)

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # ----------------------------
    # Detect QR first so its region can be excluded from box detection
    # ----------------------------
    live_result = zxingcpp.read_barcode(gray)

    # ----------------------------
    # Find Parcel Length and Width -- runs EVERY frame, tracks the real object live
    # ----------------------------
    length_cm, width_cm = 0.0, 0.0
    blur = cv2.GaussianBlur(gray, (gauss_blur, gauss_blur), 0)
    edges = cv2.Canny(blur, canny_thresh1, canny_thresh2)
    # bridge small gaps in the box's outer edge so it forms ONE closed
    # contour instead of breaking into pieces -- a broken outer edge is why
    # a small closed shape printed ON the box was winning "largest contour"
    close_kernel = np.ones((5, 5), np.uint8)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, close_kernel, iterations=2)

    # Block out the QR's region (padded/dilated) so it can never be
    # picked as the package contour, and none of its edge pixels leak through
    qr_mask_pts = None
    if live_result:
        pos = live_result.position
        qr_mask_pts = np.array([
            [pos.top_left.x, pos.top_left.y],
            [pos.top_right.x, pos.top_right.y],
            [pos.bottom_right.x, pos.bottom_right.y],
            [pos.bottom_left.x, pos.bottom_left.y],
        ], dtype=np.int32)

        qr_mask = np.zeros(edges.shape, dtype=np.uint8)
        cv2.fillPoly(qr_mask, [qr_mask_pts], 255)
        # pad outward so blurred/antialiased QR edges are fully removed too
        kernel = np.ones((QR_MASK_PAD_PX, QR_MASK_PAD_PX), np.uint8)
        qr_mask = cv2.dilate(qr_mask, kernel)
        edges[qr_mask == 255] = 0

        if show_qr_mask_debug:
            cv2.polylines(frame, [qr_mask_pts], True, (255, 0, 0), 2)  # blue outline = what's being masked

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # ignore tiny contours (printed marks/logos on the box, background clutter) --
    # only consider shapes that plausibly ARE the box, not something on/around it
    contours = [c for c in contours if cv2.contourArea(c) > MIN_BOX_AREA_PX]

    if contours:
        largest = max(contours, key=cv2.contourArea)
        rect = cv2.minAreaRect(largest)

        # ---- EMA smoothing: ease toward the new rect instead of snapping ----
        if smoothed_rect is None:
            smoothed_rect = rect
        else:
            (pc, ps, pa) = smoothed_rect
            (nc, ns, na) = rect
            sc = (pc[0] + smooth_alpha * (nc[0] - pc[0]),
                  pc[1] + smooth_alpha * (nc[1] - pc[1]))
            ss = (ps[0] + smooth_alpha * (ns[0] - ps[0]),
                  ps[1] + smooth_alpha * (ns[1] - ps[1]))
            sa = pa + smooth_alpha * (na - pa)
            smoothed_rect = (sc, ss, sa)

        rect = smoothed_rect
        (center), (width_px, length_px), angle = rect
        length_cm = max(length_px, width_px) / pixels_per_cm
        width_cm = min(length_px, width_px) / pixels_per_cm
        # ----------------------------
        # Draw Bounding Box around parcel (smoothed -- no longer jumps frame to frame)
        # ----------------------------
        box_points = cv2.boxPoints(rect)          # get 4 corner points of the rotated rect
        box_points = np.int32(box_points)          # convert to int for drawing
        cv2.drawContours(frame, [box_points], 0, (0, 255, 0), 2)  # green box, 2px thick
        cv2.putText(frame, f"{length_cm:.1f}cm x {width_cm:.1f}cm",
                    (int(center[0]) - 60, int(center[1]) - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    # NOTE: if no contour is found this frame, smoothed_rect is intentionally
    # left as-is (not reset to None) so the box holds its last known position
    # instead of disappearing/reappearing every time detection briefly drops.

    # ----------------------------
    # Status overlay (top-left), camruler-style
    # ----------------------------
    status_lines = [
        f"SCALE: {pixels_per_cm:.2f} px/cm",
        f"THRESHOLD: {canny_thresh1}-{canny_thresh2}   BLUR: {gauss_blur}",
        f"ROTATE: {'ON' if rotate_180 else 'OFF'}   QR-MASK DEBUG: {'ON' if show_qr_mask_debug else 'OFF'}",
        "C=CALIBRATE  R=ROTATE  [ ]=BLUR  - ==THRESH  D=DEBUG  Q=QUIT",
    ]
    if config_mode:
        if cal_click_1 is None:
            status_lines.append("CONFIG: click point 1")
        else:
            status_lines.append("CONFIG: click point 2")
    lineloc = 10
    for line in status_lines:
        lineloc += 25
        cv2.putText(frame, line, (10, lineloc), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, (0, 255, 255), 1, cv2.LINE_AA)

    # draw calibration click markers while in config mode
    if config_mode and cal_click_1:
        cv2.circle(frame, cal_click_1, 5, (0, 0, 255), -1)

    cv2.imshow(framename, frame)
    # debug view: shows exactly what findContours sees -- if the box's
    # outline looks broken/dotted here instead of one solid white outline,
    # that's why it's not being picked up as "the whole box"
    cv2.imshow("Edges (debug)", edges)
    current_time = time.time()
    if current_time - last_scan_time >= scan_interval:
        result = live_result  # reuse the same decode from above instead of scanning again
        if result:
            parcel_id = result.text.strip()
            print(f"\nScanned Parcel ID: {parcel_id}")
            print(f"Length : {length_cm:.2f} cm")
            print(f"Width  : {width_cm:.2f} cm")
            # ----------------------------
            # Height from ToF Sensor
            # ----------------------------
            #box_height=
            #tof_distance=Replace with ToF sensor value later
            height_cm = 0.0  #(box_height-tof_distance)    
            print(f"Height : {height_cm:.2f} cm")
            # ----------------------------
            # Volume Calculation
            # ----------------------------
            volume_cm3 = length_cm * width_cm * height_cm
            print(f"Volume : {volume_cm3:.2f} cm³")
            if parcel_id in parcel_database:
                status = parcel_database[parcel_id]["Status"].lower()
                expected_weight = parcel_database[parcel_id]["Weight"]
                print(f"Expected Weight : {expected_weight} kg")
                # Temporary placeholder — replace with actual HX711 reading
                measured_weight = expected_weight
                print(f"Measured Weight : {measured_weight} kg")
                tolerance = 0.1
                if status == "expected":
                    if abs(measured_weight - expected_weight) <= tolerance:
                        print("✅ Weight Matched")
                        print("✅ Parcel Found")
                        print("🔓 Opening Trapdoor...")
                        # -------- Servo OPEN --------
                        # servo.write(90)
                        # ----------------------------
                        # Non-blocking wait — camera stays live during 3 seconds
                        wait_start = time.time()
                        while time.time() - wait_start < 3:
                            ret, frame = cap.read()
                            if ret:
                                cv2.imshow(framename, frame)
                            if cv2.waitKey(1) & 0xFF == ord('q'):
                                break
                        print("🔒 Closing Trapdoor...")
                        # -------- Servo CLOSE --------
                        # servo.write(0)
                        # ----------------------------
                        parcel_database[parcel_id]["Status"] = "delivered"
                        with open("parcels.csv", "w", newline="") as file:
                            writer = csv.writer(file)
                            writer.writerow(["Parcel_ID", "Status", "Weight"])
                            for pid, data in parcel_database.items():
                                writer.writerow([pid, data["Status"], data["Weight"]])
                        print("[DEBUG] CSV saved successfully.")
                        print("✅ Parcel Delivered")
                    else:
                        print("❌ Weight Mismatch")
                        print("🔒 Trapdoor stays CLOSED")
                elif status == "delivered":
                    print("⚠ Already Delivered - Trapdoor stays CLOSED")
                else:
                    print("🔒 Keep Trapdoor Closed")
            else:
                print("❌ Unknown Parcel - Trapdoor stays CLOSED")
        last_scan_time = current_time

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    elif key == ord('c'):
        config_mode = True
        cal_click_1 = None
        cal_click_2 = None
        print("CONFIG: calibration mode ON. Click two points a known distance apart.")
    elif key == ord('r'):
        rotate_180 = not rotate_180
    elif key == ord('d'):
        show_qr_mask_debug = not show_qr_mask_debug
    elif key == ord('['):
        gauss_blur = max(1, gauss_blur - 2)
    elif key == ord(']'):
        gauss_blur = min(31, gauss_blur + 2)
    elif key == ord('-'):
        canny_thresh1 = max(0, canny_thresh1 - 10)
        canny_thresh2 = max(canny_thresh1 + 10, canny_thresh2 - 10)
    elif key == ord('='):
        canny_thresh1 = min(255, canny_thresh1 + 10)
        canny_thresh2 = min(255, canny_thresh2 + 10)

cap.release()
cv2.destroyAllWindows()
