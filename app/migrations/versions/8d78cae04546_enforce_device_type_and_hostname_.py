"""enforce device type and hostname constraints

Revision ID: 8d78cae04546
Revises: bd637a39b5ae
Create Date: 2026-12-18 20:34:20.956380
"""

from alembic import op


revision = "8d78cae04546"
down_revision = "bd637a39b5ae"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_devices_device_type_valid",
        "devices",
        "device_type IN ('server', 'workstation', 'laptop', 'vm', 'network', 'other')",
        schema="inventory",
    )

    op.create_check_constraint(
        "ck_devices_hostname_normalized",
        "devices",
        "hostname = lower(btrim(hostname)) AND hostname <> ''",
        schema="inventory",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_devices_hostname_normalized",
        "devices",
        schema="inventory",
        type_="check",
    )

    op.drop_constraint(
        "ck_devices_device_type_valid",
        "devices",
        schema="inventory",
        type_="check",
    )
