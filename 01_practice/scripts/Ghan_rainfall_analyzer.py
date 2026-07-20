# Ghana Rainfall Analyzer
# Week 1 Final Project

# Step 1: Create rainfall data as a dictionary
rainfall_data = {
    "Accra": 120,
    "Kumasi": 210,
    "Tamale": 340,
    "Takoradi": 180,
    "Bolgatanga": 310
}

print("Initial Rainfall Data:")
print(rainfall_data)

# Step 2: Write rainfall data to a text file
with open("rainfall.txt", "w") as file:
    for region, value in rainfall_data.items():
        file.write(f"{region},{value}\n")

print("\nData written to rainfall.txt ✅")

# Step 3: Read data back from the file
with open("rainfall.txt", "r") as file:
    lines = file.readlines()

# Convert lines to a dictionary
rainfall_dict = {}
for line in lines:
    line = line.strip()
    if not line:
        continue
    region, value = line.split(',')
    rainfall_dict[region] = int(value)

print('\nData read from file:')
print(rainfall_dict)

# Step 4: Analyze rainfall data
max_region = max(rainfall_dict, key=rainfall_dict.get)
min_region = min(rainfall_dict, key=rainfall_dict.get)
average = sum(rainfall_dict.values()) / len(rainfall_dict)

print("\n📊 Rainfall Summary")
print("--------------------")
print(f"Highest rainfall: {max_region} ({rainfall_dict[max_region]} mm)")
print(f"Lowest rainfall: {min_region} ({rainfall_dict[min_region]} mm)")
print(f"Average rainfall: {average:.1f} mm")

# Step 5: Let the user add a new region
new_region = input("\nEnter a new region name: ").title()
new_rainfall = int(input(f"Enter rainfall for {new_region} (mm): "))
rainfall_dict[new_region] = new_rainfall

# Save updated data
with open("rainfall.txt", "w") as file:
    for region, value in rainfall_dict.items():
        file.write(f"{region},{value}\n")

print(f"\n✅ Added {new_region} with {new_rainfall} mm rainfall.")