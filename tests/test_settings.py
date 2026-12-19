import pytest

from app.settings import validate_origin


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:8000",
        "https://homelab.example.com",
        "https://homelab.example.com:8443",
    ],
)
def test_valid_origin(origin):
    assert validate_origin(origin) == origin


@pytest.mark.parametrize(
    "origin",
    [
        "http://homelab.example.com",
        "http://192.168.0.241:8000",
        "https://",
        "https://homelab.example.com/",
        "https://homelab.example.com/ui/",
        "https://homelab.example.com?test=1",
        "https://user@homelab.example.com",
    ],
)
def test_invalid_origin(origin):
    with pytest.raises(ValueError):
        validate_origin(origin)
