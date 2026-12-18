import os
from pathlib import Path
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.models.device import Device

target_metadata = Device.metadata


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == "inventory"
    return True


database_url = URL.create(
    drivername="postgresql+psycopg",
    username="inventory_migrator",
    password=Path(
        "/run/secrets/inventory_migrator_password"
    ).read_text(),
    host=os.environ["DB_HOST"],
    port=5432,
    database=os.environ["DB_NAME"],
)


def run_migrations_online():
    engine = create_engine(
        database_url,
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": 5},
    )

    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table_schema="inventory",
            include_schemas=True,
            include_name=include_name,
        )

        with context.begin_transaction():
            context.run_migrations()

    engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not configured")
else:
    run_migrations_online()
