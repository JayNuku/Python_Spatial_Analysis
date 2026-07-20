# Open and write data in textfile
with open('stage.txt','w') as file:
    file.write('kumasi: 124\n')
    file.write('Accra: 231\n')
    file.write('Cape Coast: 135\n')

#Read and display the contents of the file
with open('stage.txt','r') as file:
    data = file.read()
    print('File contents:\n', data)

# Converts the content of the file into dictionary
rainfall= {}
for line in data.splitlines():
    if not line.strip():
        continue
    region, value = line.split(':')
    rainfall[region.strip()] = int(value.strip())
print('\nConverted to dictionary:', rainfall)

# find region with the highest rainfal\'
max_region = max(rainfall, key=rainfall.get)
print(f'\nHighest rainfall is in {max_region} with {rainfall[max_region]} mm' )
