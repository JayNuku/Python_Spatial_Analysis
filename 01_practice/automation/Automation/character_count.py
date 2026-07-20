message = 'It was a bright cold day in April, and the clocks were striking thirteen.'
count = {}

## keys(), value(),items() are some methods for dictionaries

for character in message:
    count.setdefault(character, 0)
    count[character] =+1
print(count)