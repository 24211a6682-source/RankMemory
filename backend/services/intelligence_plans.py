"""Tenant-bound, read-only inference. Only the plan route may persist a result."""
import asyncio
import os
from time import perf_counter
from typing import Literal
from uuid import uuid4, uuid5

from llm.config import DEFAULTS, Settings, Target
from llm.service import LLMService
from llm.types import Failure as ProviderFailure, Options
from services import grounded, preview
from services.execution import DEFER_ADVICE
from services.intelligence import Failure
from services.outcomes import recall_site_outcomes
from state.outcome_store import stored_optimization_outcomes

Model = Literal["gpt-oss", "nemotron", "kimi"]
History = Literal["none", "direct", "hindsight"]
TARGETS = {
    "gpt-oss": grounded.TARGET,
    "nemotron": Target(provider="nvidia", model=DEFAULTS["nvidia"]),
    "kimi": Target(provider="nvidia", model="moonshotai/kimi-k3.1-pro"),
}
SYSTEM = """Choose exactly one action per finding, in order. Copy index.
Use the allowed fix or defer for more evidence. Consider all synthetic outcomes
within that finding. Negative or conflicting evidence warrants caution.
For each finding copy its first synthetic_history entry's ref into experiment.
If that finding has an empty synthetic_history, set experiment to the literal "none".
Never reuse a reference for another finding, even for the same issue code.
Synthetic history does not establish causality. Never invent evidence."""


class Request(preview.Strict):
    model: Model = "gpt-oss"
    history: History = "hindsight"
    kind: Literal["models", "memory"]


class PlanOptions(preview.Options):
    model: Model | None = None


class Decision(preview.Strict):
    index: int
    action: Literal["description", "alt", "repair", "markup", "title", "defer"]
    experiment: str


class Output(preview.Strict):
    choices: list[Decision]


def enabled():
    if os.getenv("RM_PREVIEW_MODE") != "groq":
        raise Failure(503, "model_inference_disabled")


def histories(client, workspace, site, requested):
    rows = {"none": []}
    if requested == "none":
        return rows
    rows["direct"] = stored_optimization_outcomes(client, workspace, site)
    if requested != "direct":
        scope = client.memory_scope(workspace, site, test=True)
        try:
            rows["hindsight"] = recall_site_outcomes(scope, rows["direct"])
        except (Failure, PermissionError, RuntimeError):
            # Missing banks are handled by recall_site_outcomes. Never replace failed recall.
            rows["hindsight"] = None
    return rows


def inputs(report, records):
    # Keep domains, URLs, tenant IDs, free text and private evidence off provider requests.
    issues = report["on_page_seo"]["issues"]
    findings = []
    for i, issue in enumerate(issues):
        code = issue["issue_id"]
        findings.append(dict(index=i, issue=code if code in grounded.FIXES else "unknown",
                             severity=issue["severity"], fix=grounded.FIXES.get(code, "defer"), synthetic_history=[]))
        for row in records:
            if (row.issue_id, row.affected_url) == (code, issue["affected_url"]):
                entries = findings[-1]["synthetic_history"]
                entries.append(dict(ref=f"trial-{i}-{len(entries)}", outcome=row.outcome))
    return dict(findings=findings)


async def infer(snapshot, audit, model, history, records):
    enabled()
    if records is None:
        raise Failure(503, "recall_unavailable")
    if history == "none" and records:
        raise Failure(422, "wrong_history_mode")
    target = TARGETS[model]
    data = inputs(snapshot["report"], records)
    if not data["findings"]:
        raise Failure(422, "no_findings")
    started = perf_counter()
    try:
        config = Settings.load()
        settings = Settings(primary=target, retries=0, timeout=min(90, config.timeout),
                            groq=config.groq, nvidia=config.nvidia)
        async with asyncio.timeout(95), LLMService(settings) as service:
            result = await service.generate(SYSTEM, data, schema=Output,
                                            options=Options(temperature=0, max_tokens=2048, format="schema"))
    except ProviderFailure as exc:
        raise Failure(502, target.provider + "_" + exc.code) from None
    except TimeoutError:
        raise Failure(504, "inference_timeout") from None
    except ValueError:
        raise Failure(503, "provider_configuration") from None
    policy = preview.generate(snapshot, audit, history, records)
    choices = result.parsed.choices
    if len(choices) != len(policy.actions):
        raise Failure(502, "invalid_recommendation")
    plan_id = uuid4()
    actions = []
    for i, (choice, base) in enumerate(zip(choices, policy.actions, strict=True)):
        entries = data["findings"][i]["synthetic_history"]
        citation = entries[0]["ref"] if entries else "none"
        if (choice.index != i or choice.experiment != citation
                or choice.action not in ("defer", data["findings"][i]["fix"])):
            raise Failure(502, "invalid_recommendation")
        pause = base.advice in DEFER_ADVICE
        advice = base.advice
        is_executable = data["findings"][i]["fix"] != "defer"
        if choice.action == "defer" and not pause and is_executable:
            advice = "Collect more evidence before changing this page."
        explanation = f"Model chose {choice.action}. "
        if history != "none" and not entries:
            explanation += "No matching synthetic evidence for this finding. "
        if pause:
            explanation += "Safety policy pauses this tactic. "
        actions.append(base.model_copy(update=dict(action_id=uuid5(plan_id, str(i)), advice=advice,
                                                  rationale=explanation + base.rationale)))
    plan = policy.model_copy(update=dict(plan_id=plan_id, version="grounded-v2", model=target.model,
                                         actions=tuple(actions), elapsed_ms=round((perf_counter()-started)*1000, 2)))
    return plan, choices


async def selected(client, workspace, site, snapshot, audit, model, history):
    enabled()
    if history == "mock_retrieval":
        raise Failure(422, "wrong_history_mode")
    rows = await asyncio.to_thread(histories, client, workspace, site, history)
    plan, _ = await infer(snapshot, audit, model, history, rows[history])
    await asyncio.to_thread(client.audit_snapshot, workspace, site, audit, for_preview=True)
    return plan


async def compare(client, workspace, site, snapshot, audit, request):
    enabled()
    models = request.kind == "models"
    rows = await asyncio.to_thread(histories, client, workspace, site, request.history if models else "all")
    pairs = ([(m, request.history) for m in TARGETS] if models else
             [(request.model, h) for h in ("none", "direct", "hindsight")])

    async def arm(model, history):
        target = TARGETS[model]
        item = dict(model=target.model, provider=target.provider, history=history)
        try:
            plan, choices = await infer(snapshot, audit, model, history, rows[history])
        except Failure as exc:
            return dict(item, error=exc.code)
        return dict(item, elapsed_ms=plan.elapsed_ms, available=len(rows[history]),
                    actions=[dict(issue=a.finding.id, page=a.finding.page, choice=c.action,
                                  advice=a.advice, rationale=a.rationale,
                                  references=[ref.id for ref in a.experiments])
                             for a, c in zip(plan.actions, choices, strict=True)])

    arms = await asyncio.gather(*(arm(*pair) for pair in pairs))
    await asyncio.to_thread(client.audit_snapshot, workspace, site, audit, for_preview=True)
    return dict(audit_id=audit, digest=snapshot["digest"], kind=request.kind, preview_only=True, arms=arms)
