"""Simple username/password prompt and checking example.

Prompts the user for a username and password, then compares against
predefined valid credentials. The password prompt uses getpass so the
password isn't echoed.
"""

from getpass import getpass

# Valid username -> password mapping. Expand as needed.
VALID_CREDENTIALS = {
    "james": "swordfish",
}


def check_credentials(username: str, password: str) -> bool:
    """Return True when username exists and password matches.

    Comparison is exact (case-sensitive) for both username and password.
    """
    return VALID_CREDENTIALS.get(username) == password


def main() -> None:
    """Prompt for username/password with a limited number of attempts.

    The user has three attempts to supply correct credentials. On
    success the function prints a welcome message. After three failed
    attempts a lockout message is printed and the function returns.
    The function handles KeyboardInterrupt/EOFError to allow graceful
    cancellation from the terminal.
    """
    
    MAX_ATTEMPTS = 3
    attempts = 0

    while attempts < MAX_ATTEMPTS:
        try:
            username = input("Enter your username: ").strip()
            # getpass hides the typed password on the terminal
            password = getpass("Enter your password: ")
        except (KeyboardInterrupt, EOFError):
            # User cancelled input (Ctrl-C / Ctrl-D). Exit gracefully.
            print("\nInput cancelled. Exiting.")
            return

        if check_credentials(username, password):
            print(f"Hello, {username}. Access granted.")
            return
        else:
            attempts += 1
            remaining = MAX_ATTEMPTS - attempts
            if remaining > 0:
                print(
                    f"Access denied. Username or password incorrect. "
                    f"You have {remaining} attempt(s) left."
                )
            else:
                print(
                    "Access denied. Too many failed attempts. "
                    "Account locked."
                )


if __name__ == "__main__":
    main()