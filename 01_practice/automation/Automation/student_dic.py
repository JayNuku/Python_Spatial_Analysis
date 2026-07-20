student = {
    'name': 'Jonathan',
    'age' : '21',
    'course':'Geography'
}

student['university'] = 'University of Ghana' # Adds new key and value
student['age'] = 23  # updates the dict
student.pop('course') # removes 
print(student['age'])


for key, value in student.items():
    print(key, ':' , value)


# the get() method allows to check for an item whiles returning 0 for default value if nothing.