import csv
print("smart delivery box admin")
Parcel_ID=input("enter parcel id:")
Status=input("enter status:").lower()
Weight=float(input("enter weight in (kg):"))
with open("parcels.csv","r")as file:
    reader=csv.DictReader(file)
    for row in reader:
        if row["Parcel_ID"]==Parcel_ID:
            print("parcel id already exists")
            exit()
with open("parcels.csv","a",newline="")as file:
    writer=csv.writer(file)
    writer.writerow([Parcel_ID,Status,Weight])
    print("\n parcel added successfully!")