from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from app.access import get_authenticated_session
from app import monitoring, history, alerts


router = APIRouter(
    prefix="/api/v1/monitoring",
    tags=["Monitoring"],
    dependencies=[Depends(get_authenticated_session)],
)


@router.get("/hosts")
def list_monitored_hosts():
    if not monitoring.MONITORING_ENABLED:
        return {
            "status": "disabled",
            "hosts": [],
        }

    try:
        hosts = monitoring.get_all_host_metrics()

        return {
            "status": "ok",
            "hosts": hosts,
        }

    except monitoring.MonitoringError as exc:
        raise HTTPException(
            status_code=503,
            detail="Monitoring service unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc


@router.get("/containers")
def list_monitored_containers():
    if not monitoring.MONITORING_ENABLED:
        return {
            "status": "disabled",
            "containers": [],
        }

    try:
        return {
            "status": "ok",
            "containers": monitoring.get_container_metrics(),
        }

    except monitoring.MonitoringError as exc:
        raise HTTPException(
            status_code=503,
            detail="Container monitoring unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc


@router.get("/history")
def historical_metrics(
    period: Literal["1h", "6h", "24h", "7d"] = "1h",
    hostname: Literal["homelab-01", "carlos-a520m-k-v2"] = "homelab-01",
):
    if not monitoring.MONITORING_ENABLED:
        return {
            "status": "disabled",
            "series": {},
        }

    try:
        return history.get_history(period, hostname)

    except monitoring.MonitoringError as exc:
        raise HTTPException(
            status_code=503,
            detail="Historical monitoring unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc


@router.get("/alerts")
def list_infrastructure_alerts():
    if not monitoring.MONITORING_ENABLED:
        return {
            "status": "disabled",
            "alerts": [],
        }

    try:
        return {
            "status": "ok",
            "alerts": alerts.get_alerts(),
        }

    except monitoring.MonitoringError as exc:
        raise HTTPException(
            status_code=503,
            detail="Alert monitoring unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc
