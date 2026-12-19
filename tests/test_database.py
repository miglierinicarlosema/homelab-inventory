from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import engine


def test_database_role():
    with engine.connect() as connection:
        role = connection.execute(
            text("SELECT current_user")
        ).scalar_one()

    assert role == "inventory_app"


@pytest.mark.parametrize(
    "field,value,constraint",
    [
        ("device_type", "invalid", "ck_devices_device_type_valid"),
        ("hostname", "INVALID-HOSTNAME", "ck_devices_hostname_normalized"),
        ("cpu_cores", -1, "ck_devices_cpu_cores_positive"),
        ("ram_mb", 0, "ck_devices_ram_mb_positive"),
    ],
)
def test_database_constraints(field, value, constraint):
    payload = {
        "hostname": f"test-{uuid4().hex}",
        "device_type": "server",
        "cpu_cores": 2,
        "ram_mb": 4096,
    }

    payload[field] = value

    with engine.connect() as connection:
        with pytest.raises(IntegrityError) as error:
            connection.execute(
                text("""
                    INSERT INTO inventory.devices
                        (hostname, device_type, cpu_cores, ram_mb)
                    VALUES
                        (:hostname, :device_type, :cpu_cores, :ram_mb)
                """),
                payload,
            )

        assert error.value.orig.sqlstate == "23514"
        assert error.value.orig.diag.constraint_name == constraint
