import pytest

from app.auth.passwords import hash_password, verify_password
from app.auth.throttle import client_key
from app.core.config import Settings


def test_password_hash_is_salted_argon2id() -> None:
    first, second = hash_password("a long password"), hash_password("a long password")
    assert first.startswith("$argon2id$")
    assert first != second
    assert verify_password("a long password", first)
    assert not verify_password("a wrong password", first)


def test_unknown_account_never_verifies() -> None:
    assert not verify_password("no account uses this password", None)


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("203.0.113.9", "203.0.113.9"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:bbbb::9", "2001:db8:1:2::/64"),
        (None, "unknown"),
    ],
)
def test_client_key(host: str | None, expected: str) -> None:
    assert client_key(host) == expected


def test_cookies_are_secure_by_default_in_production(unit_settings: Settings) -> None:
    assert not unit_settings.session_cookie_secure
    production = unit_settings.model_copy(update={"environment": "production"})
    assert production.session_cookie_secure
    assert not production.model_copy(update={"cookie_secure": False}).session_cookie_secure
