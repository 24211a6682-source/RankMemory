"""Private PostgreSQL schema. SQLite is injected only by tests."""
import os
from pathlib import Path
from uuid import UUID

from dotenv import dotenv_values
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session


def setting(key: str) -> str:
    value = os.environ.get(key)
    if value is None:
        value = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False).get(key)
    if not value:
        raise RuntimeError(f"Missing {key}")
    return value


def engine(*, migration: bool = False) -> Engine:
    try:
        url = make_url(setting("MIGRATION_DATABASE_URL" if migration else "DATABASE_URL"))
        if (url.drivername not in ("postgresql", "postgresql+psycopg") or url.query
                or not url.host or not url.database or not url.password or not url.username):
            raise ValueError
    except (ValueError, ArgumentError):
        raise RuntimeError("Invalid PostgreSQL configuration") from None
    db = create_engine(url.set(drivername="postgresql+psycopg"), pool_pre_ping=True,
                       hide_parameters=True, connect_args={
                           "sslmode": "verify-full", "sslrootcert": setting("DATABASE_CA_FILE"),
                           "connect_timeout": 10, "prepare_threshold": None})

    @event.listens_for(db, "connect")
    def secure_connection(conn, _):
        with conn.cursor() as cur:
            cur.execute("SET search_path TO rankmemory, pg_catalog")
            if not migration:
                cur.execute("SELECT current_user, rolsuper, rolbypassrls, "
                            "has_schema_privilege(current_user,'rankmemory','CREATE') "
                            "FROM pg_roles WHERE rolname=current_user")
                if cur.fetchone() != ("rankmemory_app", False, False, False):
                    raise PermissionError("Unsafe runtime role")
                cur.execute("SELECT count(*) FROM pg_class WHERE relnamespace='rankmemory'::regnamespace "
                            "AND relkind='r' AND relrowsecurity AND relforcerowsecurity AND row_security_active(oid)")
                if cur.fetchone()[0] < 13:
                    raise PermissionError("Missing tenant row policies")
        conn.commit()
    return db


def bind(session: Session, actor: UUID, workspace: UUID | None = None) -> None:
    if session.get_bind().dialect.name == "postgresql":
        if workspace is not None:
            # Serialize short application transactions with membership revocation.
            session.execute(text("SELECT pg_advisory_xact_lock(:key)"),
                            {"key": int.from_bytes(workspace.bytes[:8], signed=True)})
        session.execute(text("SELECT set_config('rm.actor', :actor, true), "
                             "set_config('rm.workspace', :workspace, true)"),
                        {"actor": str(actor), "workspace": str(workspace) if workspace else ""})
