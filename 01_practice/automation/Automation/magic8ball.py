import random
messages = ['It is certain', 'It is decidedly so',
            'Yes definitely', 
            'Reply hazy try again',
            'Ask again later',
            'Concentrate and ask again',
            'My reply is no',
            'Outlook not so good',
            'Very doubtful']
print('Ask a yes or no question:')
input('>')
print(messages[random.randint(0,len(messages) - 1)])
"""The random.randint(0, len(messages) - 1) call produces a random num-
ber to use for the index, regardless of the size of messages. That is, you’ll get
a random number between 0 and the value of len(messages) - 1. The benefit
of this approach is that you can easily add and remove strings to and from
the messages list without changing other lines of code.
"""""