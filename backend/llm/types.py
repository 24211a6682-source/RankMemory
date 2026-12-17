from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from llm.config import ConfigModel, Target


class Failure(Exception):
    """Never include a provider body, header, credential, prompt or validation input."""

    def __init__(self, code: str, status: int | None = None, delay: float | None = None):
        self.code = code
        self.status = status
        self.delay = delay
        self.attempts: tuple[Attempt, ...] = ()
        self.usage: Usage | None = None
        super().__init__(code)

    @property
    def transient(self) -> bool:
        return self.code in {"rate_limit", "timeout", "connect_timeout", "network", "unavailable"}


class Options(ConfigModel):
    tool_mode: Literal["named", "auto", "required"] = "named"
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int = Field(default=2048, ge=1, le=131072)
    reasoning: Literal["default", "off", "on", "low", "medium", "high"] = "default"
    format: Literal["schema", "json", "prompt"] = "schema"


class Usage(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)


class Attempt(ConfigModel):
    target: Target
    elapsed_ms: float
    error: str | None = None
    status: int | None = None


class Result(ConfigModel):
    target: Target
    requested: Target
    content: str = Field(repr=False)
    parsed: Any = Field(default=None, repr=False)
    usage: Usage | None = None
    attempts: tuple[Attempt, ...]
    latency_ms: float
    fallback_used: bool
    tool_name: str | None = None


class Chunk(ConfigModel):
    target: Target
    text: str = Field(default="", repr=False)
    usage: Usage | None = None
    latency_ms: float
    final: bool = False
