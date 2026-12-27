FROM python:3.12-slim

ARG APP_UID=1000
ARG APP_GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN test "$APP_UID" -gt 0 && \
    test "$APP_GID" -gt 0 && \
    groupadd --gid "$APP_GID" appuser && \
    useradd --uid "$APP_UID" --gid "$APP_GID" \
        --create-home --no-log-init appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
