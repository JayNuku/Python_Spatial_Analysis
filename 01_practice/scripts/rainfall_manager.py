rainfall_data = {
    'Accra': 120,
    'Kumasi':360,
    'Ho':240,
    'Takoradi':180,
    'Bolgatanga':260,
    'Wa':120,
    'Oti':470
}

with open('rainfall.txt','w') as file:
    for region, value in rainfall_data.items():
        file.write(f'{region}:{value}\n')

with open('rainfall.txt','r') as file:
    data = file.readlines()
print('This is content from the file\n', data)

rainfall_dict = {}


for line in data:
    line = line.strip()
    if not line:
        continue
    print(f'DEBUG: {repr(line)}')
    region,value =line.strip().split(':')
    rainfall_dict[region] = int(value)

print(rainfall_dict)

max_region = max(rainfall_dict, key=rainfall_dict.get)
min_region = min(rainfall_dict, key=rainfall_dict.get)
average = sum(rainfall_dict.values())/len(rainfall_dict)

print(f'Highest rainfall: {max_region}({rainfall_dict[max_region]}mm)')
print(f'Lowest rainfall: {min_region} ({rainfall_dict[min_region]}mm)')
print(f'Average rainfall: {average:.1f}mm')

new_region = input("Enter region name: ")
new_rainfall = int(input("Enter rainfall (mm): "))
rainfall_dict[new_region] = new_rainfall