from datetime import datetime
from pydantic import field_validator

from pydantic import (
    BaseModel, ConfigDict, Field,
    IPvAnyAddress, IPvAnyInterface,
)


class DeviceCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    hostname: str = Field(min_length=1, max_length=253)
    device_type: str = Field(min_length=1, max_length=30)
    ip_address: IPvAnyAddress | None = None
    operating_system: str | None = Field(
        default=None, max_length=100
    )
    cpu_cores: int | None = Field(
        default=None, gt=0, le=2147483647
    )
    ram_mb: int | None = Field(
        default=None, gt=0, le=2147483647
    )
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

    hostname: str | None = Field(
        default=None, min_length=1, max_length=253
    )
    device_type: str | None = Field(
        default=None, min_length=1, max_length=30
    )
    ip_address: IPvAnyAddress | None = None
    operating_system: str | None = Field(
        default=None, max_length=100
    )
    cpu_cores: int | None = Field(
        default=None, gt=0, le=2147483647
    )
    ram_mb: int | None = Field(
        default=None, gt=0, le=2147483647
    )
    description: str | None = None

    @field_validator("hostname", "device_type")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value
