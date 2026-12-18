"""Internal dashboard/MCP boundary. Construct only from a verified subject."""
from contextlib import closing, contextmanager
from datetime import UTC, datetime
import hashlib
import json
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from memory.memory_service import MemoryService
from services.analysis_validator import validate_analysis
from services.identity import observation_time, url_domain
from services.memory_router import MemoryScope
from state.auth import is_demo_subject
from state.database import bind, setting
from state.models import (
    Activity, Analysis, Authority, Bank, Execution, Issue, Member, Outbox,
    Outcome, OutcomeOutbox, Profile, Recommendation, Website, Workspace,
)
from state.repository import Repository

MANAGE = {"owner", "admin"}
ANALYZE = MANAGE | {"analyst"}
READ = ANALYZE | {"viewer"}


def utc(value: datetime) -> datetime:
    # SQLite loses timezone offsets during round trips. Store UTC only.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Conflict(ValueError):
    """A uniqueness or integrity constraint prevented this transaction."""


class Application:
    def __init__(self, db: Engine, subject: UUID):
        if not isinstance(subject, UUID) or not subject.int:
            raise PermissionError("Verified subject required")
        self.db, self.actor = db, subject

    @contextmanager
    def _transaction(self, workspace: UUID | None = None):
        try:
            with Session(self.db) as session, session.begin():
                bind(session, self.actor, workspace)
                yield session
            return
        except IntegrityError:
            pass
        raise Conflict("Record conflicts with persisted state")

    def resolve(self) -> UUID:
        with self._transaction() as db:
            if db.get_bind().dialect.name == "postgresql":
                from sqlalchemy.dialects.postgresql import insert
            else:
                from sqlalchemy.dialects.sqlite import insert
            db.execute(insert(Profile).values(id=self.actor, active=True).on_conflict_do_nothing())
            profile = db.get(Profile, self.actor)
            if not profile or not profile.active:
                raise PermissionError("Access denied")
            return self.actor

    def create_workspace(self, name: str) -> UUID:
        if not name.strip() or len(name) > 120:
            raise ValueError("Invalid workspace name")
        key = uuid4()
        with self._transaction(key) as db:
            profile = db.get(Profile, self.actor)
            if not profile or not profile.active:
                raise PermissionError("Access denied")
            db.add(Workspace(id=key, owner_id=self.actor, name=name.strip()))
            db.flush()
            Repository(db, self.actor, key).log("workspace.created", key)
        return key

    def workspaces(self) -> list[tuple[UUID, str]]:
        with self._transaction() as db:
            profile = db.get(Profile, self.actor)
            if not profile or not profile.active:
                raise PermissionError("Access denied")
            mine = select(Member.workspace_id).filter_by(user_id=self.actor)
            spaces = select(Workspace).where(Workspace.active, or_(
                Workspace.owner_id == self.actor, Workspace.id.in_(mine))).order_by(Workspace.name)
            return [(w.id, w.name) for w in db.scalars(spaces)]

    def rename_workspace(self, workspace: UUID, name: str) -> str:
        clean = name.strip()
        if not clean or len(clean) > 120:
            raise ValueError("Invalid workspace name")
        with self._scope(workspace, {"owner"}) as repo:
            ws = repo.db.scalar(select(Workspace).filter_by(id=workspace, active=True).with_for_update())
            if not ws:
                raise PermissionError("Access denied")
            ws.name = clean
            repo.log("workspace.renamed", workspace)
            return ws.name

    def workspace_summary(self, workspace: UUID) -> dict:
        with self._scope(workspace, READ) as repo:
            ws = repo.db.scalar(select(Workspace).filter_by(id=workspace, active=True))
            if not ws:
                raise PermissionError("Access denied")
            site_ids = list(repo.db.scalars(
                select(Website.id).filter_by(workspace_id=workspace, active=True)
            ))
            counts = self._record_counts(repo.db, workspace, site_ids)
            return dict(id=workspace, name=ws.name, websites_count=len(site_ids), **counts)

    def delete_workspace(self, workspace: UUID) -> dict:
        scopes: list[MemoryScope] = []
        with self._scope(workspace, {"owner"}) as repo:
            ws = repo.db.scalar(select(Workspace).filter_by(id=workspace, active=True).with_for_update())
            if not ws:
                raise PermissionError("Access denied")
            active_sites = list(repo.db.scalars(
                select(Website).filter_by(workspace_id=workspace, active=True).with_for_update()
            ))
            site_ids = [s.id for s in active_sites]
            counts = self._record_counts(repo.db, workspace, site_ids)
            for s in active_sites:
                scopes.append(MemoryScope(s.domain, True, workspace_id=workspace, website_id=s.id))
                s.active = False
            self._close_pending_outboxes(repo.db, workspace, site_ids, "workspace_deleted")
            # Log while workspace.active is still true so PostgreSQL RLS activity check succeeds.
            repo.log("workspace.deleted", workspace)
            repo.db.flush()
            ws.active = False
        cleaned = self._cleanup_test_banks(scopes)
        return dict(
            deleted=True,
            workspace_id=workspace,
            websites_removed=len(scopes),
            audits_archived=counts["audits_count"],
            records_archived=counts["recommendations_count"] + counts["executions_count"] + counts["outcomes_count"],
            hindsight_banks_cleaned=cleaned,
        )

    @staticmethod
    def _record_counts(db: Session, workspace: UUID, site_ids: list[UUID]) -> dict:
        if not site_ids:
            return dict(audits_count=0, recommendations_count=0, executions_count=0, outcomes_count=0)
        return dict(
            audits_count=db.scalar(select(func.count()).select_from(Analysis).where(
                Analysis.workspace_id == workspace, Analysis.website_id.in_(site_ids))) or 0,
            recommendations_count=db.scalar(select(func.count()).select_from(Recommendation).where(
                Recommendation.workspace_id == workspace, Recommendation.website_id.in_(site_ids))) or 0,
            executions_count=db.scalar(select(func.count()).select_from(Execution).where(
                Execution.workspace_id == workspace, Execution.website_id.in_(site_ids))) or 0,
            outcomes_count=db.scalar(select(func.count()).select_from(Outcome).where(
                Outcome.workspace_id == workspace, Outcome.website_id.in_(site_ids))) or 0,
        )

    @staticmethod
    def _close_pending_outboxes(db: Session, workspace: UUID, site_ids: list[UUID], reason: str) -> None:
        if not site_ids:
            return
        for model in (Outbox, OutcomeOutbox):
            rows = db.scalars(select(model).where(
                model.workspace_id == workspace,
                model.website_id.in_(site_ids),
                model.status.in_(("pending", "retry")),
            ))
            for row in rows:
                row.status = "dead"
                row.error_code = reason

    @staticmethod
    def _cleanup_test_banks(scopes: list[MemoryScope]) -> int:
        if not scopes:
            return 0
        try:
            if urlsplit(setting("HINDSIGHT_BASE_URL")).scheme != "https":
                return 0
        except RuntimeError:
            return 0
        cleaned = 0
        for scope in scopes:
            try:
                with closing(MemoryService(scope)) as svc:
                    if svc.delete_test_bank():
                        cleaned += 1
            except Exception:
                continue
        return cleaned

    @contextmanager
    def _scope(self, workspace: UUID, roles: set[str]):
        with self._transaction(workspace) as db:
            repo = Repository(db, self.actor, workspace)
            repo.authorize(roles)
            yield repo

    def set_member(self, workspace: UUID, user: UUID, role: str | None) -> None:
        if is_demo_subject(self.actor):
            raise PermissionError("Demo session cannot modify workspace memberships")
        if user == self.actor or role not in {None, "viewer", "analyst", "admin"}:
            raise PermissionError("Invalid membership change")
        with self._scope(workspace, {"owner"}) as repo:
            member = repo.db.scalar(select(Member).filter_by(workspace_id=workspace, user_id=user)
                                    .with_for_update())
            if member and role is None:
                repo.db.delete(member)
            elif member:
                member.role = role
            elif role is not None:
                repo.db.add(Member(workspace_id=workspace, owner_id=self.actor, user_id=user, role=role))
            else:
                raise ValueError("Unknown member")
            repo.log("membership." + (role or "removed"), user)

    def register(self, workspace: UUID, url: str, name: str | None = None) -> UUID:
        domain = url_domain(url)
        clean_name = name.strip() if isinstance(name, str) and name.strip() else None
        if clean_name is not None and len(clean_name) > 120:
            raise ValueError("Invalid website name")
        with self._scope(workspace, MANAGE) as repo:
            if repo.db.scalar(select(Website.id).filter_by(workspace_id=workspace, domain=domain, active=True)):
                raise Conflict("Website already registered")
            site = Website(workspace_id=workspace, domain=domain, name=clean_name)
            repo.db.add(site)
            repo.db.flush()
            site_id = site.id
            repo.db.add(Authority(workspace_id=workspace, website_id=site_id))
            for test in (True, False):
                scope = MemoryScope(domain, test, workspace_id=workspace, website_id=site_id)
                repo.db.add(Bank(workspace_id=workspace, website_id=site_id,
                                 environment="test" if test else "live", bank_id=scope.bank_id))
            repo.log("website.registered", site_id)
            return site_id

    def sites(self, workspace: UUID) -> list[tuple[UUID, str]]:
        with self._scope(workspace, READ) as repo:
            return [(x.id, x.domain) for x in repo.db.scalars(
                select(Website).filter_by(workspace_id=workspace, active=True).order_by(Website.domain))]

    def site_entries(self, workspace: UUID) -> list[dict]:
        with self._scope(workspace, READ) as repo:
            return [dict(id=x.id, domain=x.domain, name=x.name) for x in repo.db.scalars(
                select(Website).filter_by(workspace_id=workspace, active=True).order_by(Website.domain))]

    def website_summary(self, workspace: UUID, site_id: UUID) -> dict:
        with self._scope(workspace, READ) as repo:
            site = repo.site(site_id)
            counts = self._record_counts(repo.db, workspace, [site.id])
            return dict(id=site.id, domain=site.domain, name=site.name, **counts)

    def update_website(self, workspace: UUID, site_id: UUID, *, name: str | None = None,
                       name_set: bool = False, url: str | None = None) -> dict:
        with self._scope(workspace, MANAGE) as repo:
            site = repo.db.scalar(select(Website).filter_by(
                workspace_id=workspace, id=site_id, active=True).with_for_update())
            if not site:
                raise PermissionError("Access denied")
            if name_set:
                clean = name.strip() if isinstance(name, str) and name.strip() else None
                if clean is not None and len(clean) > 120:
                    raise ValueError("Invalid website name")
                site.name = clean
            if url is not None:
                new_domain = url_domain(url)
                if new_domain != site.domain:
                    if repo.db.scalar(select(Website.id).filter_by(
                        workspace_id=workspace, domain=new_domain, active=True
                    )):
                        raise Conflict("Website already registered")
                    if repo.db.scalar(select(Analysis.id).filter_by(
                        workspace_id=workspace, website_id=site_id
                    )):
                        raise Conflict("Website has recorded audits and cannot change domain")
                    site.domain = new_domain
                    for bank in repo.db.scalars(select(Bank).filter_by(
                        workspace_id=workspace, website_id=site_id
                    ).with_for_update()):
                        scope = MemoryScope(new_domain, bank.environment == "test",
                                            workspace_id=workspace, website_id=site_id)
                        bank.bank_id = scope.bank_id
            repo.log("website.updated", site.id)
            return dict(id=site.id, domain=site.domain, name=site.name)

    def remove_website(self, workspace: UUID, site_id: UUID) -> dict:
        with self._scope(workspace, MANAGE) as repo:
            site = repo.db.scalar(select(Website).filter_by(
                workspace_id=workspace, id=site_id, active=True).with_for_update())
            if not site:
                raise PermissionError("Access denied")
            counts = self._record_counts(repo.db, workspace, [site.id])
            scope = MemoryScope(site.domain, True, workspace_id=workspace, website_id=site.id)
            self._close_pending_outboxes(repo.db, workspace, [site.id], "website_removed")
            site.active = False
            repo.log("website.removed", site.id)
            domain = site.domain
        cleaned = self._cleanup_test_banks([scope])
        return dict(
            removed=True,
            website_id=site_id,
            domain=domain,
            audits_archived=counts["audits_count"],
            outcomes_archived=counts["outcomes_count"],
            hindsight_cleaned=bool(cleaned),
        )

    def role(self, workspace: UUID) -> str:
        with self._transaction(workspace) as db:
            return Repository(db, self.actor, workspace).authorize(READ)

    def audit_history(self, workspace: UUID, site: UUID) -> list[dict]:
        with self._scope(workspace, READ) as repo:
            repo.site(site)
            rows = repo.db.execute(select(
                Analysis.id, Analysis.observed_at, Analysis.audit_score, Analysis.mode,
                Outbox.status).outerjoin(Outbox, Outbox.analysis_id == Analysis.id).where(
                    Analysis.workspace_id == workspace, Analysis.website_id == site,
                    Analysis.environment == "test").order_by(
                        Analysis.observed_at.desc(), Analysis.id.desc()).limit(50))
            return [dict(id=k, observed_at=utc(t), score=s, mode=m, sync_status=q)
                    for k, t, s, m, q in rows]

    def memory_scope(self, workspace: UUID, site: UUID, *, test: bool = True) -> MemoryScope:
        with self._scope(workspace, READ) as repo:
            scope = MemoryScope(repo.site(site).domain, test, workspace_id=workspace, website_id=site)
            mapped = repo.db.scalar(select(Bank.bank_id).filter_by(
                workspace_id=workspace, website_id=site, environment="test" if test else "live"))
            if scope.bank_id != mapped:
                raise PermissionError("Invalid memory assignment")
            return scope

    def require_modification_access(self, workspace: UUID, site: UUID) -> None:
        """Only a prerequisite. A separate signed-off change will still be necessary."""
        with self._scope(workspace, MANAGE) as repo:
            repo.site(site)
            auth = repo.db.scalar(select(Authority).filter_by(workspace_id=workspace, website_id=site))
            owner = repo.db.scalar(select(Workspace.owner_id).filter_by(id=workspace))
            if (not auth or auth.status != "authorized" or auth.granted_by != owner or not auth.proof_ref
                    or not auth.verified_at or not auth.expires_at
                    or not utc(auth.verified_at) <= datetime.now(UTC) < utc(auth.expires_at)):
                raise PermissionError("Active ownership proof and authorization required")

    def audit_target(self, workspace: UUID, site: UUID) -> str:
        with self._scope(workspace, ANALYZE) as repo:
            return repo.site(site).domain

    def ingest(self, workspace: UUID, site: UUID, report: dict, *, trusted_live: bool = False,
               adapter: str | None = None) -> UUID:
        """trusted_live is an internal producer capability. Never bind it from request data."""
        if adapter is not None and (adapter not in ("mock", "real") or trusted_live):
            raise ValueError("Invalid audit adapter")
        with self._scope(workspace, ANALYZE) as repo:
            website = repo.site(site)
            check = validate_analysis(report)
            if website.domain != check.domain:
                raise PermissionError("Wrong website")
            if trusted_live is not False:
                repo.authorize(MANAGE)
                if trusted_live is not True or report["data_mode"] != "live" or any(
                    s["status"] == "fallback" for s in report["data_sources"]
                ):
                    raise ValueError("Live provenance required")
            env = "live" if trusted_live else "test"
            identity = dict(workspace_id=workspace, website_id=site)
            key = dict(**identity, environment=env, external_id=report["analysis_id"])
            encoded = json.dumps(report, allow_nan=False, sort_keys=True, separators=(",", ":"))
            digest = hashlib.sha256(encoded.encode()).hexdigest()
            existing = repo.db.scalar(select(Analysis).filter_by(**key))
            if existing:
                if existing.digest != digest:
                    raise Conflict("Analysis ID reused with different content")
                return existing.id
            row = Analysis(**key, digest=digest, report=report, version=report["schema_version"],
                           observed_at=observation_time(report["analyzed_at"]), mode=report["data_mode"],
                           sources=report["data_sources"], warnings=list(check.warnings),
                           audit_score=report["on_page_seo"]["seo_score"])
            repo.db.add(row)
            repo.db.flush()
            for issue in report["on_page_seo"]["issues"]:
                repo.db.add(Issue(**identity, analysis_id=row.id, code=issue["issue_id"],
                                  page=issue["affected_url"], detail=issue))
            repo.db.add(Outbox(**identity, environment=env, analysis_id=row.id))
            repo.log("analysis.ingested" + (f".{adapter}" if adapter else ""), row.id)
            return row.id

    def audit_snapshot(self, workspace: UUID, site: UUID, key: UUID, *, for_preview=False) -> dict:
        with self._scope(workspace, ANALYZE if for_preview else READ) as repo:
            repo.site(site)
            row = repo.db.scalar(select(Analysis).filter_by(
                workspace_id=workspace, website_id=site, environment="test", id=key))
            if not row:
                raise PermissionError("Access denied")
            event = repo.db.scalar(select(Activity.event).filter_by(
                workspace_id=workspace, resource_id=key).where(
                    Activity.event.in_(("analysis.ingested.mock", "analysis.ingested.real"))))
            status = repo.db.scalar(select(Outbox.status).filter_by(
                workspace_id=workspace, website_id=site, environment="test", analysis_id=key))
            return dict(report=row.report, digest=row.digest, warnings=row.warnings, sync_status=status,
                        adapter=event.split(".")[-1] if event else "unknown")

    def analysis(self, workspace: UUID, site: UUID, key: UUID) -> dict:
        with self._scope(workspace, READ) as repo:
            repo.site(site)
            row = repo.db.scalar(select(Analysis).filter_by(workspace_id=workspace, website_id=site, id=key))
            if not row:
                raise PermissionError("Access denied")
            return dict(report=row.report, environment=row.environment, warnings=row.warnings)
