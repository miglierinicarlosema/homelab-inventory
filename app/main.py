from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import engine
from app.request_logging import RequestLoggingMiddleware
from app.routers.devices import router as devices_router
from app.routers.auth import router as auth_router
from app.routers.monitoring import router as monitoring_router
from app.routers.assistant import router as assistant_router

app = FastAPI(
    title="Homelab Inventory",
    version="0.1.0"
)


app.add_middleware(RequestLoggingMiddleware)


@app.get("/")
def root():
    return {
        "service": "homelab-inventory",
        "version": "0.1.0"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "database": "ok"
        }

    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database": "unavailable"
            }
        )


app.include_router(devices_router)
app.include_router(auth_router)
app.include_router(monitoring_router)
app.include_router(assistant_router)


app.mount(
    "/ui",
    StaticFiles(
        directory=Path(__file__).resolve().parent / "static",
        html=True,
    ),
    name="ui",
)
