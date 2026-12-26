'''Simple login module for demonstration purposes.

This module provides a `login` function that validates a username and password
against a hard‑coded credential store. In a real application you would replace
the credential store with a database lookup, hashed passwords, etc.
'''

from getpass import getpass
from typing import Dict

# In‑memory credential store (username -> password)
_CREDENTIALS: Dict[str, str] = {
    "admin": "admin123",
    "user": "password",
}


def login(username: str = None, password: str = None) -> bool:
    """Prompt for credentials (if not supplied) and verify them.

    Parameters
    ----------
    username: str, optional
        The username to authenticate. If ``None`` the user is prompted.
    password: str, optional
        The password to authenticate. If ``None`` the user is prompted using
        ``getpass`` so the password is not echoed.

    Returns
    -------
    bool
        ``True`` if the credentials match the store, ``False`` otherwise.
    """
    if username is None:
        username = input("Username: ")
    if password is None:
        password = getpass("Password: ")

    expected = _CREDENTIALS.get(username)
    if expected is None:
        print("Unknown user.")
        return False
    if password == expected:
        print("Login successful!")
        return True
    else:
        print("Invalid password.")
        return False


if __name__ == "__main__":
    # Simple CLI usage example
    login()
