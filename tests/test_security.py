from app.security import (
    hash_password,
    verify_password,
    needs_rehash,
)


def test_password_hash():
    password = "Example-Test-Password-123"
    result = hash_password(password)

    assert result != password
    assert result.startswith("$argon2id$")


def test_verify_correct_password():
    password = "Example-Test-Password-123"

    assert verify_password(
        password,
        hash_password(password),
    )


def test_reject_wrong_password():
    result = hash_password("Example-Test-Password-123")

    assert not verify_password(
        "incorrect-password",
        result,
    )


def test_unique_password_salts():
    password = "Example-Test-Password-123"

    assert hash_password(password) != hash_password(password)


def test_reject_invalid_hash():
    assert not verify_password(
        "example-password",
        "invalid-hash",
    )


def test_current_hash_needs_no_rehash():
    result = hash_password("Example-Test-Password-123")

    assert not needs_rehash(result)
