"""Deterministic, non-executable recommendations for the shared mock audit."""
import hashlib
import json
from time import perf_counter
from typing import Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict

from schemas.evidence import Ref
from schemas.outcome import OptimizationOutcome
from services.identity import observation_time
from services.intelligence import FIXTURE, Failure
from state.service import Application

Arm = Literal["none", "direct", "mock_retrieval", "hindsight"]
HISTORY = FIXTURE.with_name("synthetic_experiments.json")
RULES = {
    "SEO-META-TITLE-ISSUE": "Review a descriptive, page-specific title within 15–65 characters.",
    "SEO-META-DUP-TITLE": "Review a unique title based on the visible page heading.",
    "SEO-META-MISSING-DESC": "Draft a concise, page-specific description and check it against visible copy.",
    "SEO-IMG-MISSING-ALT": "Review each image. Describe informative images and keep decorative alt text empty.",
    "TECH-LINK-BROKEN-404": "Find the intended destination and confirm it resolves before replacing the link.",
    "GEO-SCHEMA-MISSING-LD": "Check whether visible content warrants structured data before testing markup.",
    "SEO-CONTENT-THIN": "Expand visible page copy past 250 words with domain-specific service details and FAQs.",
    "SEO-HEADING-H1-ISSUE": "Use a single descriptive H1 heading that clearly matches the primary page topic.",
    "TECH-ROBOTS-NOINDEX": "Confirm whether noindex is intentional; remove it only for pages meant to be indexed.",
    "TECH-VIEWPORT-MISSING": "Add a responsive viewport meta tag in the document head for mobile rendering.",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Options(Strict):
    history: Arm = "none"


class Action(Strict):
    action_id: UUID
    finding: Ref
    priority: Literal["high", "medium", "low"]
    advice: str
    experiments: tuple[Ref, ...]
    rationale: str


class RecommendationPlan(Strict):
    plan_id: UUID
    version: Literal["mock-v1", "groq-v1", "grounded-v2"] = "mock-v1"
    model: str = "local-rules"
    environment: Literal["test"] = "test"
    preview_only: Literal[True] = True
    audit_id: UUID
    digest: str
    history: Arm
    selected: tuple[Ref, ...]
    actions: tuple[Action, ...]
    elapsed_ms: float


class Rejected(Strict):
    error: str
    history: Arm
    audit_id: UUID
    digest: str
    model: str
    selected_ids: tuple[str, ...]


class MemoryComparisonResponse(Strict):
    without_history: RecommendationPlan | Rejected
    direct: RecommendationPlan | Rejected
    mock_retrieval: RecommendationPlan | None = None
    hindsight: RecommendationPlan | Rejected | None = None
    changed_actions: tuple[Ref, ...] | None
    evidence_only: tuple[Ref, ...] | None


def load(client: Application, workspace: UUID, site: UUID, key: UUID, *, allow_real=False):
    snapshot = client.audit_snapshot(workspace, site, key, for_preview=True)
    report = snapshot["report"]
    if allow_real and snapshot["adapter"] == "real":
        from services.intelligence import verify_crawl
        verify_crawl(report, require_fresh=False)
        issues = report["on_page_seo"]["issues"]
        if len(issues) > 20 or any(len(i["issue_id"]) > 100 or len(i["affected_url"]) > 512
                                   for i in issues):
            raise Failure(422, "preview_limit")
        return snapshot
    if snapshot["adapter"] != "mock" or report != json.loads(FIXTURE.read_bytes()):
        raise Failure(409, "mock_snapshot_required")
    return snapshot


def history_for(report):
    pages = {p["url"] for p in report["pages"]}
    records = [OptimizationOutcome.model_validate(item) for item in json.loads(HISTORY.read_bytes())]
    if len({r.experiment_id for r in records}) != len(records) or any(
        r.data_mode != "synthetic" or r.domain != report["domain"] or r.affected_url not in pages
        or r.evaluated_at > observation_time(report["analyzed_at"]) for r in records
    ):
        raise Failure(503, "invalid_mock_history")
    return records


def generate(snapshot, key, arm: Arm, records=()):
    start = perf_counter()
    report = snapshot["report"]
    issues = report["on_page_seo"]["issues"]
    targets = {(i["issue_id"], i["affected_url"]) for i in issues}
    selected = {}
    if arm != "none":
        for row in records:
            if arm == "direct" or (row.issue_id, row.affected_url) in targets:
                ref = Ref(kind="experiment", id=row.experiment_id, page=row.affected_url, origin="synthetic")
                selected[ref] = row
    # Stable per audit, policy, arm and evidence content. No model-supplied identifiers.
    fingerprint = hashlib.sha256(json.dumps(
        [r.model_dump(mode="json") for r in selected.values()], sort_keys=True).encode()).hexdigest()
    plan_id = uuid5(key, f"mock-v1:{snapshot['digest']}:{arm}:{fingerprint}")
    origin = next(s["origin"] for s in report["data_sources"]
                  if s["module"] == "on_page_and_technical_seo" and s["status"] == "success")
    actions = []
    for issue in issues:
        code, page = issue["issue_id"], issue["affected_url"]
        finding = Ref(kind="issue", id=code, page=page, origin=origin)
        matched = tuple(ref for ref, r in selected.items() if (r.issue_id, ref.page) == (code, page))
        advice = RULES.get(code, "Review the finding manually.")
        rationale = "Based on the recorded page finding alone."
        if matched:
            outcomes = {selected[ref].outcome for ref in matched}
            if outcomes == {"neutral"}:
                rationale = "The synthetic trial was neutral. It provides no evidence of improvement."
            elif outcomes == {"positive"}:
                rationale = "The synthetic association warrants a controlled retest only."
            else:
                advice = "Pause this tactic and collect independent evidence."
                rationale = "Negative or inconclusive synthetic evidence warrants review."
        actions.append(Action(action_id=uuid5(plan_id, f"{code}|{page}"), finding=finding,
                              priority=issue["severity"], advice=advice, experiments=matched,
                              rationale=rationale))
    return RecommendationPlan(plan_id=plan_id, audit_id=key, digest=snapshot["digest"], history=arm,
                              selected=tuple(selected), actions=tuple(actions),
                              elapsed_ms=round((perf_counter() - start) * 1000, 3))


def compare(snapshot, key):
    records = history_for(snapshot["report"])
    baseline = generate(snapshot, key, "none")
    direct = generate(snapshot, key, "direct", records)
    retrieved = generate(snapshot, key, "mock_retrieval", records)
    return differences(baseline, direct, retrieved)


def differences(baseline, direct, retrieved):
    if isinstance(baseline, Rejected) or isinstance(retrieved, Rejected):
        return MemoryComparisonResponse(without_history=baseline, direct=direct, hindsight=retrieved,
                                        changed_actions=None, evidence_only=None)
    changed, context = [], []
    for before, after in zip(baseline.actions, retrieved.actions, strict=True):
        if before.advice != after.advice:
            changed.append(after.finding)
        elif before.experiments != after.experiments:
            context.append(after.finding)
    return MemoryComparisonResponse(without_history=baseline, direct=direct, **{retrieved.history: retrieved},
                                    changed_actions=tuple(changed), evidence_only=tuple(context))
