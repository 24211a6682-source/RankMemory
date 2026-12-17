from typing import Literal

from pydantic import BaseModel, ConfigDict


class Ref(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    kind: Literal["issue", "experiment", "query", "availability", "report"]
    id: str
    page: str | None
    origin: Literal["live", "synthetic", "unavailable"]
