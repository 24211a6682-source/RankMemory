"""A scope must be supplied by trusted application code, never by the LLM."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID

from services.identity import canonical_domain

DataMode = Literal["synthetic", "hybrid", "live"]


@dataclass(frozen=True, slots=True)
class MemoryScope:
    domain: str
    test_mode: bool = True
    legacy_domain: str | None = None
    workspace_id: UUID | None = None
    website_id: UUID | None = None

    def __post_init__(self) -> None:
        if type(self.test_mode) is not bool:
            raise ValueError("test_mode must be boolean")
        object.__setattr__(self, "domain", canonical_domain(self.domain))
        if self.workspace_id is not None or self.website_id is not None:
            if (not isinstance(self.workspace_id, UUID) or not isinstance(self.website_id, UUID)
                    or self.legacy_domain is not None):
                raise ValueError("Tenant banks require both UUIDs and cannot alias legacy banks")
        if self.legacy_domain is not None and canonical_domain(self.legacy_domain) != self.domain:
            raise ValueError("Legacy alias belongs to another website")

    @property
    def bank_id(self) -> str:
        if self.workspace_id is not None:
            digest = sha256(f"{self.workspace_id}|{self.website_id}|{self.domain}".encode()).hexdigest()
            return f"rm-v2-{'test' if self.test_mode else 'live'}-{digest[:40]}"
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
