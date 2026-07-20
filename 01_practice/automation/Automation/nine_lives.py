import random

def initialize_game():
    """Initialize game variables and return starting values."""
    words = ['pizza', 'fairy', 'touch', 'debug', 'macbk', 'plane']
    secret_word = random.choice(words)
    clue = ['?' for _ in range(len(secret_word))]
    return secret_word, clue

def update_clue(guessed_letter, secret_word, clue):
    """Update the clue list with correctly guessed letters."""
    for index, letter in enumerate(secret_word):
        if guessed_letter == letter:
            clue[index] = guessed_letter
    return clue

def play_game():
    """Main game loop."""
    HEART_SYMBOL = u'\u2764'
    lives = 9
    secret_word, clue = initialize_game()
    
    while lives > 0:
        print(' '.join(clue))
        print(f'Lives left: {HEART_SYMBOL * lives}')
        guess = input('Guess a letter or the whole word: ').lower()

        if guess == secret_word:
            return True

        if guess in secret_word:
            clue = update_clue(guess, secret_word, clue)
            if '?' not in clue:
                return True
        else:
            print('Incorrect. You lose a life')
            lives -= 1
    
    return False

def main():
    """Run the game and handle win/lose conditions."""
    won = play_game()
    if won:
        print('You won! The secret word was ' + secret_word)
    else:
        print('You lost! The secret word was ' + secret_word)

if __name__ == '__main__':
    main()
