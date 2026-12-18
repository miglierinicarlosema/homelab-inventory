from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel, ConfigDict, Field,
    IPvAnyAddress, IPvAnyInterface,
    BeforeValidator, field_validator,
)


DeviceType = Literal[
    "server",
    "workstation",
    "laptop",
    "vm",
    "network",
    "other",
]


def normalize_hostname(value):
    if isinstance(value, str):
        return value.strip().lower()
    return value


Hostname = Annotated[
    str,
    Field(min_length=1, max_length=253),
    BeforeValidator(normalize_hostname),
]

RamMiB = Annotated[
    int,
    Field(
        gt=0,
        le=2147483647,
        description="Memoria RAM reconocida por el sistema en MiB",
    ),
]


class DeviceCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    hostname: Hostname
    device_type: DeviceType
    ip_address: IPvAnyAddress | None = None
    operating_system: str | None = Field(
        default=None, max_length=100
    )
    cpu_cores: int | None = Field(
        default=None, gt=0, le=2147483647
    )
    ram_mb: RamMiB | None = None
    description: str | None = None


class DeviceRead(DeviceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ip_address: IPvAnyAddress | IPvAnyInterface | None
    created_at: datetime
    updated_at: datetime


class DeviceUpdate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    hostname: Hostname | None = None
    device_type: DeviceType | None = None
    ip_address: IPvAnyAddress | None = None
    operating_system: str | None = Field(
        default=None, max_length=100
    )
    cpu_cores: int | None = Field(
        default=None, gt=0, le=2147483647
    )
    ram_mb: RamMiB | None = None
    description: str | None = None

    @field_validator("hostname", "device_type")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value
