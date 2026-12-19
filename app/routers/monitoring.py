from fastapi import APIRouter, Depends, HTTPException

from app.access import get_authenticated_session
from app import monitoring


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
        host = monitoring.get_host_metrics()

        return {
            "status": "ok",
            "hosts": [host],
        }

    except monitoring.MonitoringError as exc:
        raise HTTPException(
            status_code=503,
            detail="Monitoring service unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc
