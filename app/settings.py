import os
import re

from urllib.parse import urlsplit


LOCAL_ORIGIN = "http://localhost:8000"


def validate_origin(value: str) -> str:
    if value == LOCAL_ORIGIN:
        return value

    parsed = urlsplit(value)

    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "APP_ORIGIN must use HTTPS outside local development"
        )

    hostname = parsed.hostname

    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", hostname):
        raise ValueError("Invalid origin hostname")

    port = parsed.port

    expected = f"https://{hostname}"

    if port is not None and port != 443:
        expected += f":{port}"

    if value != expected:
        raise ValueError("APP_ORIGIN must be a canonical origin")

    return value


APP_ORIGIN = validate_origin(
    os.environ.get("APP_ORIGIN", LOCAL_ORIGIN)
)

COOKIE_SECURE = APP_ORIGIN.startswith("https://")

COOKIE_NAME = (
    "__Host-inventory_session"
    if COOKIE_SECURE
    else "inventory_session"
)
