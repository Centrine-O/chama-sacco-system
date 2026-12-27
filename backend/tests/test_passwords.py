from app.modules.auth.passwords import hash_password, verify_password

# Fake password used only in these tests.
PASSWORD = "fake-password-for-tests"


def test_hash_does_not_contain_the_password() -> None:
    password_hash = hash_password(PASSWORD)

    assert password_hash.startswith("$argon2id$")
    assert PASSWORD not in password_hash


def test_same_password_gets_a_different_hash_each_time() -> None:
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


def test_correct_password_is_accepted() -> None:
    assert verify_password(PASSWORD, hash_password(PASSWORD)) is True


def test_wrong_password_is_rejected() -> None:
    assert verify_password("wrong-password", hash_password(PASSWORD)) is False


def test_damaged_hash_is_rejected() -> None:
    assert verify_password(PASSWORD, "not-a-real-hash") is False
