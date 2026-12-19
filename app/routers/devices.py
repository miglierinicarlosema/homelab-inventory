from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.access import (
    get_authenticated_session,
    require_admin_write,
)
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceRead, DeviceUpdate

router = APIRouter(
    prefix="/api/v1/devices",
    tags=["Devices"],
    dependencies=[Depends(get_authenticated_session)],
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
    dependencies=[Depends(require_admin_write)],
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


@router.get(
    "/{device_id}",
    response_model=DeviceRead,
    responses={404: {"description": "Device not found"}},
)
def get_device(
    device_id: Annotated[
        int, Path(ge=1, le=9223372036854775807)
    ],
    db: DatabaseSession,
):
    device = db.get(Device, device_id)

    if device is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found",
        )

    return device


@router.patch(
    "/{device_id}",
    response_model=DeviceRead,
    dependencies=[Depends(require_admin_write)],
)
def update_device(
    device_id: Annotated[
        int, Path(ge=1, le=9223372036854775807)
    ],
    changes: DeviceUpdate,
    db: DatabaseSession,
):
    device = get_device(device_id, db)

    for field, value in changes.model_dump(
        exclude_unset=True
    ).items():
        setattr(device, field, value)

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

    db.refresh(device)

    return device


@router.delete(
    "/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(require_admin_write)],
)
def delete_device(
    device_id: Annotated[
        int, Path(ge=1, le=9223372036854775807)
    ],
    db: DatabaseSession,
):
    device = get_device(device_id, db)

    db.delete(device)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
