"""Authenticated dashboard discovery, registration, test snapshots and read-only recall."""
import os
from contextlib import closing
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends
from hindsight_client_api.exceptions import NotFoundException
from pydantic import BaseModel, ConfigDict, Field

from memory.memory_service import MemoryService, missing_bank
from services.identity import url_domain
from services.intelligence import Failure
from state.database import setting
from state.dependencies import application
from state.service import Application

router = APIRouter(prefix="/api/v1/workspaces")
SITES = "/{workspace_id}/websites"
SITE = SITES + "/{website_id}"


class WorkspaceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    name: str = Field(min_length=1, max_length=120)


class SiteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str = Field(max_length=300)


@router.get("")
def spaces(client: Application = Depends(application)):
    return [dict(id=k, name=n) for k, n in client.workspaces()]


@router.post("", status_code=201)
def create(body: WorkspaceInput, client: Application = Depends(application)):
    return dict(id=client.create_workspace(body.name))


@router.get(SITES)
def websites(workspace_id: UUID, client: Application = Depends(application)):
    role = client.role(workspace_id)
    return dict(role=role, audit_mode=os.getenv("RM_AUDIT_MODE", "mock"),
                preview_mode=os.getenv("RM_PREVIEW_MODE", "mock"),
                sites=[dict(id=k, domain=n) for k, n in client.sites(workspace_id)])


@router.post(SITES, status_code=201)
def register(workspace_id: UUID, body: SiteInput, client: Application = Depends(application)):
    try:
        domain = url_domain(body.url)
        if body.url not in ("https://" + domain, "https://" + domain + "/"):
            raise ValueError()
    except ValueError:
        raise Failure(422, "https_origin_required") from None
    return dict(id=client.register(workspace_id, body.url))


@router.get(SITE + "/audits")
def history(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    return client.audit_history(workspace_id, website_id)


@router.get(SITE + "/memories")
def memories(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    scope = client.memory_scope(workspace_id, website_id, test=True)
    try:
        if urlsplit(setting("HINDSIGHT_BASE_URL")).scheme != "https":
            raise ValueError()
        with closing(MemoryService(scope)) as service:
            try:
                recall = service.recall_structured(scope.bank_id, "Website audit findings and experiment outcomes")
            except NotFoundException as exc:
                if not missing_bank(exc, scope.bank_id):
                    raise
                return []
    except Exception:
        raise Failure(503, "recall_unavailable") from None
    if recall.bank_id != scope.bank_id or client.memory_scope(workspace_id, website_id, test=True) != scope:
        raise PermissionError()
    entries = {}
    for fact in (*recall.results, *recall.source_facts.values()):
        meta = fact.metadata or {}
        kind = meta.get("memory_type")
        if (meta.get("domain") != scope.domain or meta.get("environment") != "test"
                or meta.get("data_mode") not in ("synthetic", "hybrid", "live")
                or kind not in ("optimization_outcome", "audit_observation", "audit_summary")
                or not fact.document_id):
            continue
        entries[fact.id] = dict(kind=kind, mode=meta["data_mode"], date=fact.occurred_start,
                                reference=meta.get("experiment_id") or meta.get("analysis_id"),
                                text=fact.text[:600])
    return sorted(entries.values(), key=lambda item: item["date"] or "", reverse=True)[:50]
