"""Internal dashboard/MCP boundary. Construct only from a verified subject."""
import hashlib
import json
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from services.analysis_validator import validate_analysis
from services.identity import observation_time, url_domain
from services.memory_router import MemoryScope
from state.database import bind
from state.models import Analysis, Authority, Bank, Issue, Member, Outbox, Profile, Website, Workspace
from state.repository import Repository
from state.models import Activity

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

    @contextmanager
    def _scope(self, workspace: UUID, roles: set[str]):
        with self._transaction(workspace) as db:
            repo = Repository(db, self.actor, workspace)
            repo.authorize(roles)
            yield repo

    def set_member(self, workspace: UUID, user: UUID, role: str | None) -> None:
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

    def register(self, workspace: UUID, url: str) -> UUID:
        domain = url_domain(url)
        with self._scope(workspace, MANAGE) as repo:
            site = Website(workspace_id=workspace, domain=domain)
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
