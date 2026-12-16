"""Fixed provider origins. Configuration belongs to trusted application code."""
import os
import re
from pathlib import Path
from typing import Literal, Self

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

Provider = Literal["nvidia", "groq"]
BASE = {"nvidia": "https://integrate.api.nvidia.com/v1", "groq": "https://api.groq.com/openai/v1"}
DEFAULTS = {"nvidia": "nvidia/nemotron-3-ultra-550b-a55b", "groq": "openai/gpt-oss-120b"}
MODEL_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,159}")


class ConfigModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True, allow_inf_nan=False)


class Target(ConfigModel):
    provider: Provider
    model: str

    @field_validator("model")
    @classmethod
    def valid_model(cls, value: str) -> str:
        if not MODEL_ID.fullmatch(value) or ".." in value:
            raise ValueError("Invalid model identifier")
        return value

    @model_validator(mode="after")
    def supported_endpoint(self) -> Self:
        if self.provider == "nvidia" and self.model in (
            "nvidia/nemotron-3-super-120b-a12b", "openai/gpt-oss-120b"
        ):
            raise ValueError("Deprecated NVIDIA endpoint")
        return self


class Settings(ConfigModel):
    primary: Target = Target(provider="nvidia", model=DEFAULTS["nvidia"])
    fallback: Target | None = None
    nvidia: SecretStr | None = Field(default=None, exclude=True, repr=False)
    groq: SecretStr | None = Field(default=None, exclude=True, repr=False)
    timeout: float = Field(default=60, gt=0, le=300)
    retries: int = Field(default=2, ge=0, le=5)
    max_delay: float = Field(default=30, ge=0, le=120)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if self.primary == self.fallback:
            raise ValueError("Fallback must be distinct")
        return self

    def credential(self, provider: Provider) -> str | None:
        value = self.nvidia if provider == "nvidia" else self.groq
        if value is None:
            return None
        key = value.get_secret_value()
        return key if re.fullmatch(r"[!-~]+", key) else None

    @classmethod
    def load(cls, path: Path | None = None) -> Self:
        env = dotenv_values(path or Path(__file__).resolve().parents[1] / ".env", interpolate=False)
        def get(name: str, default: str = "") -> str:
            return os.environ.get(name, env.get(name) or default)

        def select(prefix: str, default: str) -> Target | None:
            provider = get(prefix + "PROVIDER", default)
            model = get(prefix + "MODEL", DEFAULTS.get(provider, ""))
            if not provider and not model:
                return None
            return Target.model_validate({"provider": provider, "model": model})

        return cls.model_validate({
            "primary": select("LLM_", "nvidia"), "fallback": select("LLM_FALLBACK_", ""),
            "timeout": get("LLM_TIMEOUT_SECONDS", "60"), "retries": get("LLM_RETRIES", "2"),
            "max_delay": get("LLM_MAX_RETRY_DELAY", "30"),
            "nvidia": get("NVIDIA_API_KEY"), "groq": get("GROQ_API_KEY"),
        })
