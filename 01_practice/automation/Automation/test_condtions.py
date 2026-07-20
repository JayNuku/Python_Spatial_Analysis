# test_conditions.py
from conditions import check_credentials, VALID_CREDENTIALS

def test_correct_credentials():
    assert check_credentials("james", "swordfish") is True

def test_wrong_password():
    assert check_credentials("james", "wrong") is False

def test_unknown_user():
    assert check_credentials("nobody", "whatever") is False