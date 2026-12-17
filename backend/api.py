"""Run from backend with uvicorn api:app."""
import asyncio
import os
from pathlib import Path
from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from services.intelligence import Failure, Options, Producer, configured
from services import execution_routes, grounded, preview
from services.dashboard import router
from state.dependencies import application
from state.service import Application, Conflict

app = FastAPI()
app.include_router(router)
app.include_router(execution_routes.router)
ROOT = "/api/v1/workspaces/{workspace_id}/websites/{website_id}/audits"


@app.exception_handler(Failure)
async def producer_error(request, exc):
    return JSONResponse({"error_code": exc.code}, status_code=exc.status)


@app.exception_handler(PermissionError)
@app.exception_handler(Conflict)
@app.exception_handler(RequestValidationError)
@app.exception_handler(SQLAlchemyError)
async def safe_error(request, exc):
    status, code = {
        PermissionError: (403, "access_denied"),
        Conflict: (409, "analysis_conflict"),
        RequestValidationError: (422, "invalid_request"),
    }.get(type(exc), (503, "storage_unavailable"))
    return JSONResponse({"error_code": code}, status_code=status)


def scorecard(client, workspace, site, key):
    snapshot = client.audit_snapshot(workspace, site, key)
    report = snapshot.pop("report")
    seo = report["on_page_seo"]
    citations = report["ai_citation_analysis"] or {"status": "unavailable"}
    return dict(
        **snapshot, audit_id=key, environment="test", analysis_id=report["analysis_id"],
        schema_version=report["schema_version"], target_url=report["target_url"],
        domain=report["domain"], analyzed_at=report["analyzed_at"], data_mode=report["data_mode"],
        pages_crawled=report["crawl_summary"]["pages_crawled"], seo_score=seo["seo_score"],
        keywords=report["keyword_analysis"]["primary_keywords"],
        metrics=seo["site_metrics"], methodology=seo["score_methodology"]["methodology_version"],
        issues=[{k: issue[k] for k in ("issue_id", "affected_url", "severity", "title","evidence","extracted_value")}
                for issue in seo["issues"]],
        citations={k: citations.get(k) for k in ("status", "engine_used", "queries_tested_count",
                                                 "domain_cited_count", "brand_mentioned_count",
                                                 "citation_rate")},
        sources=[{k: source.get(k) for k in ("module", "provider", "origin", "status","notes")}
                 for source in report["data_sources"]],
    )


@app.post(ROOT)
async def audit(workspace_id: UUID, website_id: UUID, options: Options = Options(),
                client: Application = Depends(application), producer: Producer = Depends(configured)):
    domain = await asyncio.to_thread(client.audit_target, workspace_id, website_id)
    report = await producer.audit(domain, options)
    key = await asyncio.to_thread(client.ingest, workspace_id, website_id, report, adapter=producer.mode)
    return await asyncio.to_thread(scorecard, client, workspace_id, website_id, key)


@app.get(ROOT + "/{audit_id}")
def read_audit(workspace_id: UUID, website_id: UUID, audit_id: UUID,
               client: Application = Depends(application)):
    return scorecard(client, workspace_id, website_id, audit_id)


def real_preview(client, workspace, site, audit, snapshot, arm=None):
    mode = os.getenv("RM_PREVIEW_MODE", "mock")
    if mode == "mock" and arm != "hindsight":
        return None
    if mode == "mock":
        raise Failure(422, "wrong_history_mode")
    if mode != "groq":
        raise Failure(503, "preview_configuration")
    scope = client.memory_scope(workspace, site, test=True)
    result = asyncio.run(grounded.run(snapshot, audit, scope, arm))
    client.audit_snapshot(workspace, site, audit, for_preview=True)
    return result


@app.post(ROOT + "/{audit_id}/recommendations")
def recommend(workspace_id: UUID, website_id: UUID, audit_id: UUID,
              options: preview.Options = preview.Options(),
              client: Application = Depends(application)) -> preview.RecommendationPlan:
    snapshot = preview.load(client, workspace_id, website_id, audit_id, allow_real=True)
    if snapshot["adapter"] == "real":
        if options.history != "none" or os.getenv("RM_PREVIEW_MODE") != "groq":
            raise Failure(409, "real_audit_requires_groq_without_history")
        plan = asyncio.run(grounded.infer(snapshot, audit_id, "none", []))
        client.audit_snapshot(workspace_id, website_id, audit_id, for_preview=True)
        return plan
    result = real_preview(client, workspace_id, website_id, audit_id, snapshot, options.history)
    if result:
        return result
    records = preview.history_for(snapshot["report"]) if options.history != "none" else ()
    return preview.generate(snapshot, audit_id, options.history, records)


@app.post(ROOT + "/{audit_id}/comparison")
def comparison(workspace_id: UUID, website_id: UUID, audit_id: UUID,
               client: Application = Depends(application)) -> preview.MemoryComparisonResponse:
    snapshot = preview.load(client, workspace_id, website_id, audit_id)
    return (real_preview(client, workspace_id, website_id, audit_id, snapshot)
            or preview.compare(snapshot, audit_id))


@app.get("/preview", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).resolve().parents[1] / "frontend/preview.html", headers={
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                                   "connect-src 'self'; frame-ancestors 'none'; form-action 'none'",
        "Cache-Control": "no-store",
    })


@app.get("/preview.js", include_in_schema=False)
def dashboard_script():
    return FileResponse(Path(__file__).resolve().parents[1] / "frontend/preview.js",
                        media_type="text/javascript")


@app.get("/preview/learning", include_in_schema=False)
def learning_replay():
    """Public fixture-only recordings. No tenant lookup or inference on page load."""
    import json
    folder = Path(__file__).resolve().parents[1] / "frontend"
    return [json.loads((folder / name).read_bytes())
            for name in ("learning.json", "learning-initial.json")]
