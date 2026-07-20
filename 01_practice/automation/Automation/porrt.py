
# Write into the file
with open('porrt.txt', 'w') as file:
    file.write('Savanna: 234\n')
    file.write('Kumasi: 245\n')
    file.write('Ho: 159\n')
    file.write('Cape Coast:120\n')
    file.write('Ahafo: 250\n')
# Read the data from the file
with open('porrt.txt', 'r') as file:
    data= file.read()
print('This is the content of the file:\n',data)

# Turn the text into dictionary
rainfall = {}
for line in data.splitlines(): # split into separate lines
    if not line.strip():  # skips empty lines
        continue
    region, values= line.split(':')  # Separate region from rainfall
    rainfall[region.strip()] = int(values.strip())
print('\nConverted to dictionary',rainfall)

#computation for region with the highest rainfall
max_region = max(rainfall, key=rainfall.get)
min_region = min(rainfall, key=rainfall.get)
print(f'\nHighest rainfall is in {max_region} with {rainfall[max_region]} mm')

min_region = max(rainfall, key=rainfall.get)
print(f'\nHighest rainfall is in {min_region} with {rainfall[min_region]} mm')

