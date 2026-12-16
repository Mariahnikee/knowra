"""Password hashing with Argon2id."""

from threading import BoundedSemaphore

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()

# Each hash uses 64 MiB on purpose. Without a cap, a burst of logins could exhaust memory.
_slots = BoundedSemaphore(4)


def limit_concurrent_hashes(slots: int) -> None:
    """Set how many hashes may run at once, from the settings when the app starts."""
    global _slots
    _slots = BoundedSemaphore(slots)


# Checked when an email is unknown, so response times do not reveal who has an account.
_DUMMY_HASH = _hasher.hash("no account uses this password")


def hash_password(password: str) -> str:
    with _slots:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password. Pass None for an unknown account to spend the same time and fail."""
    with _slots:
        try:
            matches = _hasher.verify(password_hash or _DUMMY_HASH, password)
        except (VerificationError, InvalidHashError):
            return False
    return matches and password_hash is not None
