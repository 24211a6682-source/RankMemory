"""Configuration is read only when creating a real Hindsight client."""

import os
from pathlib import Path

from dotenv import dotenv_values
from hindsight_client import Hindsight


def get_hindsight_client() -> Hindsight:
    settings = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    api_key = os.environ.get("HINDSIGHT_API_KEY", settings.get("HINDSIGHT_API_KEY"))
    base_url = os.environ.get("HINDSIGHT_BASE_URL", settings.get("HINDSIGHT_BASE_URL"))
    if not api_key or not base_url:
        raise RuntimeError("Missing Hindsight environment variables")
    return Hindsight(base_url=base_url, api_key=api_key, timeout=120.0)
