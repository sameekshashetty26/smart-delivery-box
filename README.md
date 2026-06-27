Project Title: Smart delivery box
Description:  Delivery fraud and Parcel theft are increasing day by day .Our Smart Delivery Box uses sensor fusion, OpenCV, ZXing and AI to verify every package before securely storing it.
Physical mechanism:
1.	Upper lid: Opened by a heavy duty servo motor.
2.	Inspection platform: Linear actuator slides the deadbolts to lock and unlock the  inspection platform suspended on weight sensors (Load cells + HX711)
3.	Trapdoor: This is controlled by a servo which drops the package into a secure bottom vault.

The RPi camera along with ZXing and OpenCV can find the item category in the package. The temperature sensor finds out the temperature of the package which could be cold if it contains perishable items.
A secondary platforms is opened in this case using a servo which is a cold chamber and contains dry ice, this keeps the items in the cold storage chamber.



Sensor fusion & Artificial Intelligence
1.A RaspberryPi Camera captures the image (sent to the Qualcomm processor) and scans the barcode the python program running on Linux uses OpenCv and ZXing (for barcode) to check the tracking number against the stored database.
Scanning the barcode gives information such as the item category, expected weight and similarly, expected density.
If the package is accepted it is placed on the inspection platform.
2) The camera captures another image and estimates the volume using OpenCV and the 4 load cells placed  at four corners in a Wheatstone Bridge configuration.
The OpenCV pipeline is as follows:
•	Image Pre-Processing – The image is converted into 2D shades of gray (grayscale conversion) and undergoes gaussian conversion which smoothens out the surface irregularities using mathematical filter functions.
•	Background Subtraction – Here, the package is isolated from the load cell using Absolute Difference and a clean photo is obtained.
•	Setting Threshold & Contour detection – Any picture brighter than a set value (255) becomes pure white, else black. OpenCV runs an algorithm to find the exact continuous white boundary against the black background.
•	Extracting exact length & breadth– OpenCV runs an algorithm to find the exact dimensions using smallest possible rectangles.
•	Calculating height- OpenCV algorithm compares apparent and real height of the parcel and uses perspective scaling.

The 4 Load cell arrangement eliminates off-center placement errors these produce tiny analog signals which with the help of HX711(amplifier) is converted into digital data which is read by STM32 microcontroller gives the weight of the package to the Qualcomm processor.
3. A Python program calculates density using the weight and volume (density=weight/volume) the AI compares the density with the expected range.
If the density is normal. 
4.The Qualcomm processor sends a command to STM32 which rotates the servo motor making the package drop into the secure compartment.
If the density is abnormal, the package refuses to accept the package.
