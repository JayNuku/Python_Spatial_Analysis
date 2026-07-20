my_pets = ['Zophie','Pooka','Fat-tail']
print('Enter a pet name:')
name = input('>').title()
if name in my_pets:
    print(f'Yes I have your pet {name} in my list')
else:
    print('Sorry i do not have' + name + ' in my list')

