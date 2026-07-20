with open('region_rainfall.txt', 'w') as file:
    file.write('Greater Accra: 280\n')
    file.write('Ashanti Region: 270\n')
    file.write('North East Region: 320\n')
    file.write('Volta Region: 340\n')
    file.write('Central Region: 250\n')
    file.write('Northen Region: 390\n')

#Read the data back
with open('region_rainfall.txt','r') as file:
    data = file.read()
    print('File contents:\n', data)

# Convert text into a python dictionary
rainfall = {}
for line in data.splitlines():
    if not line.strip():
        continue
    region, value = line.split(':') # separate region from rainfall
    rainfall[region.strip()] = int(value.strip())

print('\n Converted to dictionary:', rainfall)

#
