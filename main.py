import cv2
import csv
import time
import zxingcpp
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
cap = cv2.VideoCapture(0)
scan_interval = 3
last_scan_time = 0
print("Smart Delivery Box Started...")
print("Press 'q' to Exit")
while True:
    ret, frame = cap.read()
    if not ret:
        break
    cv2.imshow("Smart Delivery Box", frame)
    current_time = time.time()
    if current_time - last_scan_time >= scan_interval:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        result = zxingcpp.read_barcode(gray)
        if result:
            parcel_id = result.text.strip()
            print(f"\nScanned Parcel ID: {parcel_id}")
            # ----------------------------
            # Find Parcel Length and Width
            # ----------------------------
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            blur = cv2.GaussianBlur(gray, (5, 5), 0)
            edges = cv2.Canny(blur, 50, 150)
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                largest = max(contours, key=cv2.contourArea)
                rect = cv2.minAreaRect(largest)
                (center), (width_px, length_px), angle = rect
                PIXELS_PER_CM = 15.0      # Replace with your calibration value
                length_cm = max(length_px, width_px) / PIXELS_PER_CM
                width_cm = min(length_px, width_px) / PIXELS_PER_CM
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
                                cv2.imshow("Smart Delivery Box", frame)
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
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break
cap.release()
cv2.destroyAllWindows()
