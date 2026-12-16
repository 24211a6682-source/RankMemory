"""A scope must be supplied by trusted application code, never by the LLM."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from services.identity import canonical_domain

DataMode = Literal["synthetic", "hybrid", "live"]


@dataclass(frozen=True, slots=True)
class MemoryScope:
    domain: str
    test_mode: bool = True
    legacy_domain: str | None = None

    def __post_init__(self) -> None:
        if type(self.test_mode) is not bool:
            raise ValueError("test_mode must be boolean")
        object.__setattr__(self, "domain", canonical_domain(self.domain))
        if self.legacy_domain is not None and canonical_domain(self.legacy_domain) != self.domain:
            raise ValueError("Legacy alias belongs to another website")

    @property
    def bank_id(self) -> str:
        key = self.legacy_domain.lower().strip() if self.legacy_domain else self.domain
        suffix = sha256(key.encode()).hexdigest()[:16]
        return f"rankmemory-{'test' if self.test_mode else 'live'}-{suffix}"

    @classmethod
    def route(cls, domain: str, data_mode: DataMode, test_mode: bool = True) -> "MemoryScope":
        if data_mode not in ("synthetic", "hybrid", "live") or type(test_mode) is not bool:
            raise ValueError("Invalid memory routing policy")
        return cls(domain, test_mode or data_mode != "live")

    def authorize(self, domain: str, data_mode: DataMode) -> None:
        if self.route(domain, data_mode, self.test_mode) != MemoryScope(self.domain, self.test_mode):
            raise PermissionError("Memory scope mismatch")
