from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceRead

router = APIRouter(
    prefix="/api/v1/devices",
    tags=["Devices"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[DeviceRead])
def list_devices(
    db: DatabaseSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
):
    statement = (
        select(Device)
        .order_by(Device.id)
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.post(
    "",
    response_model=DeviceRead,
    status_code=status.HTTP_201_CREATED,
)
def create_device(
    device: DeviceCreate,
    db: DatabaseSession,
):
    new_device = Device(**device.model_dump())

    db.add(new_device)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        if (
            getattr(exc.orig, "sqlstate", None) == "23505"
            and getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            ) == "devices_hostname_key"
        ):
            raise HTTPException(
                status_code=409,
                detail="Hostname already registered",
            ) from exc

        raise

    db.refresh(new_device)

    return new_device
