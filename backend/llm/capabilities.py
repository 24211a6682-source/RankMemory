"""Active probes. Only run on explicit request. No function implementation is registered."""
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict

from llm.config import ConfigModel, Target
from llm.service import LLMService, elapsed
from llm.types import Attempt, Failure, Options, Usage

Capability = Literal["schema", "stream", "tool"]
LOOKUP = "SEO-META-MISSING-DESC"


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    issue_id: str


class ProbeResult(ConfigModel):
    name: Capability
    status: str
    latency_ms: float
    attempts: tuple[Attempt, ...]
    usage: Usage | None
    http: int | None = None


async def probe(service: LLMService, target: Target, name: Capability) -> ProbeResult:
    start = perf_counter()
    attempts = ()
    measured = http = None
    try:
        if name == "stream":
            answer = ""
            ended = False
            async for part in service.stream("Reply with the single word READY.", {}, target=target,
                                             options=Options(max_tokens=1024)):
                answer += part.text
                measured = part.usage or measured
                ended = part.final
            status = "valid" if ended and answer.strip() == "READY" else "stream_mismatch"
        else:
            result = await service.generate(
                "Return the provided issue_id unchanged in the requested JSON or function.",
                {"issue_id": LOOKUP}, target=target, schema=Lookup, options=Options(max_tokens=1024),
                tool="lookup_issue" if name == "tool" else None, allow_fallback=False,
            )
            attempts, measured = result.attempts, result.usage
            status = "valid" if result.parsed.issue_id == LOOKUP else "argument_mismatch"
    except Failure as error:
        status, http = error.code, error.status
        attempts, measured = error.attempts, error.usage
    return ProbeResult(name=name, status=status, latency_ms=elapsed(start), http=http,
                       attempts=attempts, usage=measured)
