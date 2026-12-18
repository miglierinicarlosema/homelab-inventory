import os
from pathlib import Path

import psycopg
from psycopg import sql

ROLES = ("inventory_migrator", "inventory_app")

config = {
    "host": os.environ["DB_HOST"],
    "dbname": os.environ["DB_NAME"],
    "port": 5432,
    "connect_timeout": 5,
}


def read_secret(name):
    return Path(f"/run/secrets/{name}").read_text()


def bootstrap():
    with psycopg.connect(
        **config,
        user=os.environ["DB_ADMIN_USER"],
        password=os.environ["DB_ADMIN_PASSWORD"],
    ) as conn:

        with conn.cursor() as cur:

            for role in ROLES:
                cur.execute(
                    "SELECT 1 FROM pg_roles WHERE rolname = %s",
                    (role,),
                )

                if cur.fetchone():
                    print(f"[OK] Role already exists: {role}")
                    continue

                password = read_secret(f"{role}_password")

                verifier = conn.pgconn.encrypt_password(
                    password.encode(conn.info.encoding),
                    role.encode(conn.info.encoding),
                    b"scram-sha-256",
                ).decode("ascii")

                cur.execute(
                    sql.SQL("""
                        CREATE ROLE {}
                        LOGIN NOSUPERUSER NOCREATEDB
                        NOCREATEROLE NOREPLICATION NOBYPASSRLS
                        PASSWORD {}
                    """).format(
                        sql.Identifier(role),
                        sql.Literal(verifier),
                    )
                )

                print(f"[OK] Role created: {role}")

            cur.execute("""
                CREATE SCHEMA IF NOT EXISTS inventory
                AUTHORIZATION inventory_migrator
            """)

            cur.execute("""
                SELECT pg_get_userbyid(nspowner)
                FROM pg_namespace
                WHERE nspname = 'inventory'
            """)

            if cur.fetchone()[0] != "inventory_migrator":
                raise RuntimeError("Unexpected schema owner")

            cur.execute(
                sql.SQL("""
                    GRANT CONNECT ON DATABASE {}
                    TO inventory_migrator, inventory_app
                """).format(sql.Identifier(config["dbname"]))
            )

            cur.execute("""
                GRANT USAGE ON SCHEMA inventory
                TO inventory_app
            """)

            cur.execute("""
                ALTER DEFAULT PRIVILEGES
                FOR ROLE inventory_migrator
                IN SCHEMA inventory
                GRANT SELECT, INSERT, UPDATE, DELETE
                ON TABLES TO inventory_app
            """)

            cur.execute("""
                ALTER DEFAULT PRIVILEGES
                FOR ROLE inventory_migrator
                IN SCHEMA inventory
                GRANT USAGE, SELECT
                ON SEQUENCES TO inventory_app
            """)

    print("[OK] Schema and permissions configured")

    for role in ROLES:
        with psycopg.connect(
            **config,
            user=role,
            password=read_secret(f"{role}_password"),
        ) as conn:
            conn.execute("SELECT 1")

        print(f"[OK] Connection verified: {role}")

    print("[OK] Database bootstrap completed")


if __name__ == "__main__":
    try:
        bootstrap()
    except psycopg.Error as exc:
        raise SystemExit(
            f"Bootstrap failed: {type(exc).__name__}, "
            f"SQLSTATE={exc.sqlstate}"
        ) from None
