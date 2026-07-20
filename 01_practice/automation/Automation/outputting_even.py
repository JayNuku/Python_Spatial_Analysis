# my original block of code
#for i in range(2,101,2):
#    print(i)
"""" this is how i define a function that print eve numbers when called everytime
def even_numb():
    for i in range(2,101,2):
        print(i)
even_numb()
"""
# Now how do i create a function that prints and also saves the numbers?
def even_num():
    evens = []
    for i in range(2,101,2):
        evens.append(i)
    return evens
even_numbers = even_num()
print(even_numbers)

even_num()