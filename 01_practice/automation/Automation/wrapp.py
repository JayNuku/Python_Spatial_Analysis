# 1️⃣ Write the data to a file
with open('rainfall.txt', 'w') as file:
    file.write('Accra: 120\n')
    file.write('Tamale: 340\n')
    file.write('Kumasi: 210\n')

# 2️⃣ Read the data back
with open('rainfall.txt','r') as file:
    data = file.read()
    print("File contents:\n", data)

# 3️⃣ Convert text into a Python dictionary
rainfall = {}
for line in data.splitlines():       # split into separate lines
    if not line.strip():             # skip empty lines
        continue
    region, value = line.split(':')  # separate region from rainfall
    rainfall[region.strip()] = int(value.strip())

print("\nConverted to dictionary:", rainfall)

# 4️⃣ Find region with the highest rainfall
max_region = max(rainfall, key=rainfall.get)
print(f"\nHighest rainfall is in {max_region} with {rainfall[max_region]} mm")