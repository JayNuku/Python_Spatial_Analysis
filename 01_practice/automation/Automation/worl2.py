with open('region_rainfall.txt', 'w') as file:
    file.write('Greater Accra: 280\n')
    file.write('Ashanti Region: 270\n')
    file.write('North East Region: 320\n')
    file.write('Volta Region: 340\n')
    file.write('Central Region: 250\n')
    file.write('Northen Region: 390\n')

with open('region_rainfall.txt', 'r') as file:
    data = file.read()
#print('This is the data from the file:\n', data)

# Convert the text into python dictionary

rainfall = {}
for line in data.splitlines():
    if not line.strip():
        continue
    region, value = line.split(':')
    region = region.strip()
    value = int(value.strip())
    rainfall[region] = value

max_region = max(rainfall, key=rainfall.get)
print(f'The highest rainfall is in {max_region} with {rainfall[max_region]} mm')


