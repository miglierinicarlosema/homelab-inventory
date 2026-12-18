import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

password = Path(
    "/run/secrets/inventory_app_password"
).read_text()

database_url = URL.create(
    drivername="postgresql+psycopg",
    username=os.environ["DB_USER"],
    password=password,
    host=os.environ["DB_HOST"],
    port=5432,
    database=os.environ["DB_NAME"],
)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=2,
    pool_timeout=3,
    connect_args={"connect_timeout": 3},
)
