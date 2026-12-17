"""Composition for future FastAPI routes and token-authenticated MCP requests."""
from functools import lru_cache
from uuid import UUID

from fastapi import Depends
from sqlalchemy.engine import Engine

from state.auth import authenticated_user, verifier
from state.database import engine
from state.service import Application


@lru_cache(maxsize=1)
def runtime_engine() -> Engine:
    return engine()


def application(subject: UUID = Depends(authenticated_user)) -> Application:
    client = Application(runtime_engine(), subject)
    client.resolve()
    return client


def application_for_token(access_token: str) -> Application:
    """Only delegate a user's Supabase token via a trusted server-side exchange."""
    return application(verifier().subject(access_token))
