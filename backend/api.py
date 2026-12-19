"""Run from backend with uvicorn api:app."""
import asyncio
from services import intelligence_plans as intelligence
from contextlib import asynccontextmanager
import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from services.intelligence import Failure, Options, Producer, configured
from services import execution_routes, grounded, preview, quick_routes
from services.dashboard import router
from state.auth import demo_sessions
from state.database import setting
from state.dependencies import application, application_for_token, runtime_engine
from state.service import Application, Conflict


def parse_cors_origins(raw: str | None = None) -> list[str]:
    """Allow only explicit HTTPS origins (or local dev origins when RM_DEV_CORS=1)."""
    value = os.getenv("RM_CORS_ORIGINS", "") if raw is None else raw
    dev = os.getenv("RM_DEV_CORS") == "1"
    origins: list[str] = []
    for item in value.split(","):
        candidate = item.strip()
        if not candidate:
            continue
        url = urlsplit(candidate)
        if url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
            raise ValueError("CORS origin must not contain credentials, path, query, or fragment")
        is_https = url.scheme == "https" and bool(url.hostname)
        is_dev = dev and url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1")
        if not (is_https or is_dev):
            raise ValueError(f"Unsupported CORS origin: {candidate}")
        origins.append(candidate.rstrip("/"))
    return origins


def configure_cors(target: FastAPI, raw: str | None = None) -> list[str]:
    origins = parse_cors_origins(raw)
    if origins:
        target.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
            max_age=600,
        )
    return origins


app = FastAPI(openapi_url=None if os.getenv("RM_ENV") == "production" else "/openapi.json")
configure_cors(app)
app.include_router(router)
app.include_router(execution_routes.router)
app.include_router(quick_routes.router)
ROOT = "/api/v1/workspaces/{workspace_id}/websites/{website_id}/audits"


@app.get("/health", include_in_schema=False)
def health():
    return {
        "status": "ok",
        "service": "rankmemory-api",
        "audit_mode": os.getenv("RM_AUDIT_MODE", "mock"),
        "preview_mode": os.getenv("RM_PREVIEW_MODE", "mock"),
    }


@app.post("/api/v1/demo-session", include_in_schema=False)
def create_demo_session():
    try:
        session = demo_sessions().issue()
        client = Application(runtime_engine(), demo_sessions().verify(session["access_token"]))
        client.resolve()
        if not client.workspaces():
            client.create_workspace("Demo Workspace")
    except PermissionError:
        return JSONResponse({"error_code": "demo_session_unavailable"}, status_code=403)
    except Exception:
        return JSONResponse({"error_code": "demo_session_unavailable"}, status_code=503)
    return JSONResponse(session, headers={"Cache-Control": "no-store"})


@app.get("/health/ready", include_in_schema=False)
async def readiness():
    try:
        def check_db():
            with runtime_engine().connect() as conn:
                conn.execute(text("SELECT 1"))

        await asyncio.to_thread(check_db)
        if os.getenv("RM_AUDIT_MODE") == "real":
            await configured().health()
        if urlsplit(setting("HINDSIGHT_BASE_URL")).scheme != "https":
            raise ValueError("Invalid Hindsight URL")
    except Exception:
        return JSONResponse({"status": "unavailable", "error_code": "service_unready"}, status_code=503)
    return {"status": "ready", "service": "rankmemory-api"}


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
    tech = report.get("technical_seo") or {}
    citations = report["ai_citation_analysis"] or {"status": "unavailable"}
    return dict(
        **snapshot, audit_id=key, environment="test", analysis_id=report["analysis_id"],
        schema_version=report["schema_version"], target_url=report["target_url"],
        domain=report["domain"], analyzed_at=report["analyzed_at"], data_mode=report["data_mode"],
        pages_crawled=report["crawl_summary"]["pages_crawled"],
        pages_discovered=report["crawl_summary"]["pages_discovered"],
        seo_score=seo["seo_score"],
        keywords=report["keyword_analysis"]["primary_keywords"],
        metrics=seo["site_metrics"], methodology=seo["score_methodology"]["methodology_version"],
        technical={
            "https_enabled": tech.get("https_enabled"),
            "mobile_viewport_present": tech.get("mobile_viewport_present"),
            "robots_txt": tech.get("robots_txt"),
            "sitemap_xml": tech.get("sitemap_xml"),
            "broken_links_count": len(tech.get("broken_links") or []),
        },
        pages=[{
            "url": p["url"],
            "is_homepage": p["is_homepage"],
            "status_code": p["status_code"],
            "response_time_ms": p["response_time_ms"],
            "title": (p.get("html_metadata") or {}).get("title"),
            "title_length": (p.get("html_metadata") or {}).get("title_length", 0),
            "meta_description_length": (p.get("html_metadata") or {}).get("meta_description_length", 0),
            "canonical_url": (p.get("html_metadata") or {}).get("canonical_url"),
            "word_count": (p.get("content") or {}).get("word_count", 0),
            "images_missing_alt": (p.get("content") or {}).get("images_missing_alt", 0),
            "has_json_ld": ((p.get("content") or {}).get("structured_data") or {}).get("has_json_ld", False),
        } for p in report["pages"]],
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
              options: intelligence.PlanOptions = intelligence.PlanOptions(),
              client: Application = Depends(application)) -> preview.RecommendationPlan:
    snapshot = preview.load(client, workspace_id, website_id, audit_id, allow_real=True)
    if options.model is not None or (snapshot["adapter"] == "real" and options.history == "hindsight"):
        return asyncio.run(intelligence.selected(client, workspace_id, website_id, snapshot, audit_id,
                                                 options.model or "gpt-oss", options.history))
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


@app.post(ROOT + "/{audit_id}/intelligence")
async def compare_intelligence(workspace_id: UUID, website_id: UUID, audit_id: UUID,
                               options: intelligence.Request, client: Application = Depends(application)):
    snapshot = await asyncio.to_thread(preview.load, client, workspace_id, website_id, audit_id, allow_real=True)
    return await intelligence.compare(client, workspace_id, website_id, snapshot, audit_id, options)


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
