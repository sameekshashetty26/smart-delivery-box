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
        parcel_database[row["Parcel_ID"]] = row["Status"]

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
        #blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        result = zxingcpp.read_barcode(gray)

        if result:

            parcel_id = result.text.strip()
            print(f"\nScanned Parcel ID: {parcel_id}")

            if parcel_id in parcel_database:

                status = parcel_database[parcel_id].lower()

                if status == "expected":

                    print("✅ Parcel Found")
                    print("🔓 Opening Trapdoor...")

                    # -------- Servo OPEN --------
                    # servo.write(90)
                    # ----------------------------

                    # Non-blocking wait - camera keeps running during 3 seconds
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

                    parcel_database[parcel_id] = "delivered"

                    with open("parcels.csv", "w", newline="") as file:
                        writer = csv.writer(file)
                        writer.writerow(["Parcel_ID", "Status"])
                        for pid, stat in parcel_database.items():
                            writer.writerow([pid, stat])

                    print("[DEBUG] CSV saved successfully.")
                    print("✅ Parcel Delivered")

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