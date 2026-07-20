import random, sys, time

WIDTH = 100 # The number of columns

try:
    # For each column, when the counter is 0, no stream is shown.
    # Otherwise, it acts as a counter for how many times a 1 or 0 should be displated in that column.
    columns = [0] * WIDTH
    while True:
        # Loops over each column:
        for i in range(WIDTH):
            if random.random() < 0.02:
                columns[i] = random.randint(4,14)
            
            # Prints a character in this column

            if columns[i] == 0:
                print(' ', end='')
            else:
                print(random.choice([0,1]), end='')
                columns [i] -= 1 
        print()
        time.sleep(0.1)

except KeyboardInterrupt:
    sys.exit()