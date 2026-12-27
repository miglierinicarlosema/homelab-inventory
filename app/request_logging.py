import logging
import re
import time

from fastapi.routing import APIRoute


logger = logging.getLogger("uvicorn.error")

METHODS = {
    "GET", "POST", "PUT", "PATCH", "DELETE",
    "HEAD", "OPTIONS",
}


class RequestLoggingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status = None

        async def capture_response(message):
            nonlocal status

            if message["type"] == "http.response.start":
                status = message["status"]

            await send(message)

        try:
            await self.app(scope, receive, capture_response)

        except Exception:
            if status is None:
                status = 500
            raise

        finally:
            if status is not None:
                method = scope.get("method", "")

                if method not in METHODS:
                    method = "OTHER"

                route = scope.get("route")
                path = route.path if isinstance(route, APIRoute) else "-"

                if not re.fullmatch(r"/[A-Za-z0-9_./{}-]{0,120}", path):
                    path = "-"

                duration = int(
                    (time.perf_counter() - started) * 1000
                )

                level = (
                    logging.ERROR if status >= 500
                    else logging.WARNING if status >= 400
                    else logging.INFO
                )

                logger.log(
                    level,
                    "HOMELAB_HTTP method=%s route=%s "
                    "status=%d duration_ms=%d",
                    method,
                    path,
                    status,
                    duration,
                )
