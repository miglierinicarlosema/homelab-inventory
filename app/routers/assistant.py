import os
import time

from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StrictBool

from app import assistant, monitoring
from app.access import require_admin_write


ASSISTANT_ENABLED = (
    os.environ.get("ASSISTANT_ENABLED", "false").lower()
    == "true"
)

SECRET_PATH = Path("/run/secrets/ccad_api_key")

MIN_INTERVAL = 60

diagnosis_lock = Lock()
last_started = None


router = APIRouter(
    prefix="/api/v1/assistant",
    tags=["Assistant"],
    dependencies=[Depends(require_admin_write)],
)


class DiagnosisRequest(BaseModel):
    confirm_external_processing: StrictBool


def read_api_key():
    try:
        with SECRET_PATH.open(encoding="utf-8") as handle:
            key = handle.read(4097)
    except (OSError, UnicodeError) as exc:
        raise assistant.AssistantError(
            "Assistant credentials unavailable"
        ) from exc

    key = key.strip()

    if not key or len(key) > 4096:
        raise assistant.AssistantError(
            "Invalid assistant credentials"
        )

    if not key.isascii() or any(c.isspace() for c in key):
        raise assistant.AssistantError(
            "Invalid assistant credentials"
        )

    return key


@router.post("/diagnose")
def diagnose_infrastructure(payload: DiagnosisRequest):
    global last_started

    if not ASSISTANT_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="AI assistant disabled",
        )

    if not payload.confirm_external_processing:
        raise HTTPException(
            status_code=400,
            detail="External processing confirmation required",
        )

    if not monitoring.MONITORING_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="Monitoring disabled",
        )

    if not diagnosis_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Diagnosis already running",
        )

    try:
        now = time.monotonic()

        if last_started is not None:
            elapsed = now - last_started

            if elapsed < MIN_INTERVAL:
                remaining = max(
                    1, int(MIN_INTERVAL - elapsed + 1)
                )

                raise HTTPException(
                    status_code=429,
                    detail="Diagnosis rate limit exceeded",
                    headers={
                        "Retry-After": str(remaining)
                    },
                )

        api_key = read_api_key()

        last_started = time.monotonic()

        host = monitoring.get_host_metrics()
        containers = monitoring.get_container_metrics()

        result = assistant.diagnose(
            api_key,
            host,
            containers,
        )

        references = [
            {
                "reference": f"container-{index}",
                "name": container["name"],
            }
            for index, container in enumerate(
                containers[:assistant.MAX_CONTAINERS],
                start=1,
            )
        ]

        return {
            "status": "ok",
            "model": assistant.CCAD_MODEL,
            "diagnosis": result,
            "container_references": references,
        }

    except (
        assistant.AssistantError,
        monitoring.MonitoringError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Infrastructure diagnosis unavailable",
            headers={"Cache-Control": "no-store"},
        ) from exc

    finally:
        diagnosis_lock.release()
