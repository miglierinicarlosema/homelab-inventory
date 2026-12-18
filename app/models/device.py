from datetime import datetime
from ipaddress import (
    IPv4Address, IPv6Address,
    IPv4Interface, IPv6Interface,
)

from sqlalchemy import (
    BigInteger, Integer, String, Text,
    DateTime, Identity, CheckConstraint, func,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Device(Base):
    __tablename__ = "devices"

    __table_args__ = (
        CheckConstraint(
            "cpu_cores > 0",
            name="ck_devices_cpu_cores_positive",
        ),
        CheckConstraint(
            "ram_mb > 0",
            name="ck_devices_ram_mb_positive",
        ),
        CheckConstraint(
            "device_type IN ('server', 'workstation', 'laptop', 'vm', 'network', 'other')",
            name="ck_devices_device_type_valid",
        ),
        CheckConstraint(
            "hostname = lower(btrim(hostname)) AND hostname <> ''",
            name="ck_devices_hostname_normalized",
        ),
        {"schema": "inventory"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(), primary_key=True
    )

    hostname: Mapped[str] = mapped_column(
        String(253), unique=True, nullable=False
    )

    device_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    ip_address: Mapped[
        IPv4Address | IPv6Address |
        IPv4Interface | IPv6Interface | None
    ] = mapped_column(INET, nullable=True)

    operating_system: Mapped[str | None] = mapped_column(
        String(100)
    )

    cpu_cores: Mapped[int | None] = mapped_column(Integer)

    ram_mb: Mapped[int | None] = mapped_column(Integer)

    description: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
