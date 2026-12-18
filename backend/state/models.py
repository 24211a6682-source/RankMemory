"""UUID identities and composite foreign keys enforce site and workspace ancestry."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON, Boolean, CheckConstraint as Check, DateTime, Float, ForeignKey as FK,
    ForeignKeyConstraint as Link, Index, Integer, String, UniqueConstraint as Unique, func, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col


class Base(DeclarativeBase):
    pass


class Entity(Base):
    __abstract__ = True
    id: Mapped[UUID] = col(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = col(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = col(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Profile(Entity):
    __tablename__ = "profiles"
    id: Mapped[UUID] = col(primary_key=True)  # Supabase sub, never generated locally
    active: Mapped[bool] = col(Boolean, default=True)


class Workspace(Entity):
    __tablename__ = "workspaces"
    name: Mapped[str] = col(String(120))
    owner_id: Mapped[UUID] = col(FK("profiles.id"), index=True)
    active: Mapped[bool] = col(default=True)
    __table_args__ = (Check("length(trim(name)) > 0"), Unique("id", "owner_id"))


class Member(Entity):
    __tablename__ = "memberships"
    workspace_id: Mapped[UUID]
    owner_id: Mapped[UUID]
    user_id: Mapped[UUID] = col(FK("profiles.id"), index=True)
    role: Mapped[str] = col(String(16))
    __table_args__ = (Unique("workspace_id", "user_id"),
                      Link(["workspace_id", "owner_id"], ["workspaces.id", "workspaces.owner_id"]),
                      Check("owner_id <> user_id"),
                      Check("role IN ('admin','analyst','viewer')"))


class Website(Entity):
    __tablename__ = "websites"
    workspace_id: Mapped[UUID] = col(FK("workspaces.id"))
    domain: Mapped[str] = col(String(253))
    name: Mapped[str | None] = col(String(120), nullable=True)
    active: Mapped[bool] = col(default=True)
    __table_args__ = (
        Unique("workspace_id", "id"),
        Index(
            "uq_websites_active_domain",
            "workspace_id",
            "domain",
            unique=True,
            postgresql_where=text("active"),
            sqlite_where=text("active = 1"),
        ),
        Check("domain = lower(trim(domain)) AND length(domain) > 0"),
        Check("name IS NULL OR length(trim(name)) > 0", name="ck_websites_name_nonempty"),
    )


class SiteEntity(Entity):
    __abstract__ = True
    workspace_id: Mapped[UUID]
    website_id: Mapped[UUID]


def site_link():
    return Link(["workspace_id", "website_id"], ["websites.workspace_id", "websites.id"])


def lineage(table, key):
    return Link(["workspace_id", "website_id", key],
                [f"{table}.{k}" for k in ("workspace_id", "website_id", "id")])


def parent_key():
    return Unique("workspace_id", "website_id", "id")


class Authority(SiteEntity):
    __tablename__ = "authorities"
    status: Mapped[str] = col(String(16), default="public")
    proof_ref: Mapped[str | None]
    verified_at: Mapped[datetime | None] = col(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = col(DateTime(timezone=True))
    granted_by: Mapped[UUID | None] = col(FK("profiles.id"))
    __table_args__ = (
        site_link(), Unique("workspace_id", "website_id"),
        Check("status IN ('public','verified','authorized','revoked')"),
        Check("status IN ('public','revoked') OR (proof_ref IS NOT NULL AND length(trim(proof_ref)) > 0 "
              "AND verified_at IS NOT NULL AND expires_at IS NOT NULL AND expires_at > verified_at)"),
        Check("status != 'authorized' OR granted_by IS NOT NULL"),
    )


class Analysis(SiteEntity):
    __tablename__ = "analyses"
    external_id: Mapped[str]
    version: Mapped[str]
    mode: Mapped[str]
    environment: Mapped[str]
    observed_at: Mapped[datetime] = col(DateTime(timezone=True))
    audit_score: Mapped[int]
    report: Mapped[dict] = col(JSON)
    sources: Mapped[list] = col(JSON)
    warnings: Mapped[list] = col(JSON)
    digest: Mapped[str] = col(String(64))
    __table_args__ = (
        site_link(), parent_key(), Unique("workspace_id", "website_id", "environment", "external_id"),
        Unique("workspace_id", "website_id", "environment", "id"),
        Check("mode IN ('synthetic','hybrid','live') AND environment IN ('test','live')"),
        Check("environment != 'live' OR mode = 'live'"),
        Check("audit_score BETWEEN 0 AND 100"),
        Index("analysis_history", "workspace_id", "website_id", "observed_at"),
    )


class Issue(SiteEntity):
    __tablename__ = "issues"
    analysis_id: Mapped[UUID]
    code: Mapped[str]
    page: Mapped[str]
    detail: Mapped[dict] = col(JSON)
    __table_args__ = (lineage("analyses", "analysis_id"), parent_key(),
                      Unique("analysis_id", "code", "page"))


class Recommendation(SiteEntity):
    __tablename__ = "recommendations"
    issue_id: Mapped[UUID]
    analysis_id: Mapped[UUID | None]
    plan_id: Mapped[UUID | None]
    change_hash: Mapped[str | None] = col(String(64))
    proposal: Mapped[dict] = col(JSON)
    status: Mapped[str] = col(default="proposed")
    __table_args__ = (lineage("issues", "issue_id"), lineage("analyses", "analysis_id"), parent_key(),
                      Check("status IN ('proposed','approved','rejected','expired')"),
                      Index("recommendation_issue", "workspace_id", "website_id", "issue_id"))


class Approval(SiteEntity):
    __tablename__ = "approvals"
    recommendation_id: Mapped[UUID]
    actor_id: Mapped[UUID] = col(FK("profiles.id"))
    decision: Mapped[str] = col(String(16))
    change_hash: Mapped[str] = col(String(64))
    reason: Mapped[str] = col(String(500), default="")
    expires_at: Mapped[datetime | None] = col(DateTime(timezone=True))
    __table_args__ = (
        lineage("recommendations", "recommendation_id"),
        parent_key(),
        Check("decision IN ('approved','rejected')"),
        Check("length(change_hash) = 64"),
        Check("decision != 'approved' OR expires_at IS NOT NULL"),
        Index("approval_recommendation", "workspace_id", "website_id", "recommendation_id"),
    )


class Execution(SiteEntity):
    __tablename__ = "executions"
    recommendation_id: Mapped[UUID]
    approval_id: Mapped[UUID]
    experiment_id: Mapped[UUID]
    actor_id: Mapped[UUID] = col(FK("profiles.id"))
    idempotency_key: Mapped[str] = col(String(128))
    connector: Mapped[str] = col(String(32))
    environment: Mapped[str] = col(String(16))
    change_hash: Mapped[str] = col(String(64))
    status: Mapped[str] = col(String(16))
    before_state: Mapped[dict] = col(JSON)
    after_state: Mapped[dict] = col(JSON)
    receipt: Mapped[dict] = col(JSON)
    rolled_back_by: Mapped[UUID | None] = col(FK("profiles.id"))
    rolled_back_at: Mapped[datetime | None] = col(DateTime(timezone=True))
    rollback_receipt: Mapped[dict | None] = col(JSON)
    error_code: Mapped[str | None] = col(String(64))
    __table_args__ = (
        lineage("recommendations", "recommendation_id"),
        lineage("approvals", "approval_id"),
        lineage("experiments", "experiment_id"),
        parent_key(),
        Unique("approval_id"),
        Unique("workspace_id", "website_id", "idempotency_key"),
        Check("connector IN ('isolated_test') AND environment IN ('test')"),
        Check("status IN ('applied','failed','rolled_back')"),
        Check("length(change_hash) = 64 AND length(trim(idempotency_key)) > 0"),
        Check("(status = 'rolled_back') = (rolled_back_at IS NOT NULL AND rolled_back_by IS NOT NULL)"),
        Index("execution_history", "workspace_id", "website_id", "created_at"),
    )


class Experiment(SiteEntity):
    __tablename__ = "experiments"
    recommendation_id: Mapped[UUID]
    status: Mapped[str] = col(default="planned")
    __table_args__ = (lineage("recommendations", "recommendation_id"), parent_key(),
                      Check("status IN ('planned','applied','measuring','evaluated','failed','rolled_back')"))


class Measurement(SiteEntity):
    __tablename__ = "measurements"
    experiment_id: Mapped[UUID]
    metric: Mapped[str]
    value: Mapped[float | None] = col(Float)
    source: Mapped[str]
    origin: Mapped[str]
    verified: Mapped[bool] = col(default=False)
    observed_at: Mapped[datetime] = col(DateTime(timezone=True))
    __table_args__ = (
        lineage("experiments", "experiment_id"),
        Unique("experiment_id", "metric", "observed_at", "source"),
        Check("origin IN ('synthetic','live','unavailable') AND length(trim(source)) > 0"),
        Check("(origin='unavailable') = (value IS NULL)"),
        Check("NOT verified OR (origin='live' AND value IS NOT NULL)"),
        Check("metric IN ('average_search_position','organic_clicks','citation_rate')"),
        Check("value IS NULL OR (value >= 0 AND value < 1e100 AND "
              "(metric!='citation_rate' OR value<=1) AND "
              "(metric!='average_search_position' OR value>=1) AND "
              "(metric!='organic_clicks' OR value=floor(value)))"),
    )


class Bank(SiteEntity):
    __tablename__ = "banks"
    environment: Mapped[str]
    bank_id: Mapped[str] = col(unique=True)
    __table_args__ = (site_link(), Unique("workspace_id", "website_id", "environment"),
                      Check("environment IN ('test','live')"))


class Outbox(SiteEntity):
    __tablename__ = "outbox"
    environment: Mapped[str]
    analysis_id: Mapped[UUID] = col(unique=True)
    status: Mapped[str] = col(default="pending")
    attempts: Mapped[int] = col(Integer, default=0)
    available_at: Mapped[datetime] = col(DateTime(timezone=True), server_default=func.now())
    lease: Mapped[UUID | None]
    error_code: Mapped[str | None]
    __table_args__ = (
        Link(["workspace_id", "website_id", "environment"],
             ["banks.workspace_id", "banks.website_id", "banks.environment"]),
        Link(["workspace_id", "website_id", "environment", "analysis_id"],
             ["analyses.workspace_id", "analyses.website_id", "analyses.environment", "analyses.id"]),
        Check("status IN ('pending','leased','retry','sent','dead') AND attempts >= 0"),
        Check("(status='leased') = (lease IS NOT NULL)"),
        Index("outbox_due", "workspace_id", "status", "available_at"),
    )


class Activity(Entity):
    __tablename__ = "activity"
    workspace_id: Mapped[UUID] = col(FK("workspaces.id"))
    actor_id: Mapped[UUID] = col(FK("profiles.id"))
    event: Mapped[str]
    resource_id: Mapped[UUID]
    __table_args__ = (Index("activity_history", "workspace_id", "created_at"),)


class Outcome(SiteEntity):
    __tablename__ = "outcomes"
    experiment_id: Mapped[UUID]
    execution_id: Mapped[UUID]
    actor_id: Mapped[UUID] = col(FK("profiles.id"))
    classification: Mapped[str] = col(String(16))
    hindsight_outcome: Mapped[str] = col(String(16))
    implemented_at: Mapped[datetime] = col(DateTime(timezone=True))
    evaluated_at: Mapped[datetime] = col(DateTime(timezone=True))
    metrics_before: Mapped[dict] = col(JSON)
    metrics_after: Mapped[dict] = col(JSON)
    evidence: Mapped[str] = col(String(1000))
    source: Mapped[str] = col(String(200))
    data_mode: Mapped[str] = col(String(16))
    measurement_verified: Mapped[bool] = col(Boolean, default=False)
    causality_verified: Mapped[bool] = col(Boolean, default=False)
    document_id: Mapped[str] = col(String(64))
    __table_args__ = (
        lineage("experiments", "experiment_id"),
        lineage("executions", "execution_id"),
        parent_key(),
        Unique("experiment_id"),
        Check("classification IN ('improved','degraded','unchanged','inconclusive')"),
        Check("hindsight_outcome IN ('positive','negative','neutral','inconclusive')"),
        Check("data_mode IN ('synthetic','live')"),
        Check("evaluated_at >= implemented_at"),
        Check("length(trim(evidence)) > 0 AND length(trim(source)) > 0 AND length(document_id) = 64"),
        Check("NOT measurement_verified AND NOT causality_verified"),
        Index("outcome_history", "workspace_id", "website_id", "evaluated_at"),
    )


class OutcomeOutbox(SiteEntity):
    __tablename__ = "outcome_outbox"
    environment: Mapped[str] = col(String(16))
    outcome_id: Mapped[UUID]
    idempotency_key: Mapped[str] = col(String(128))
    status: Mapped[str] = col(String(16), default="pending")
    attempts: Mapped[int] = col(Integer, default=0)
    available_at: Mapped[datetime] = col(DateTime(timezone=True), server_default=func.now())
    lease: Mapped[UUID | None]
    error_code: Mapped[str | None] = col(String(64))
    receipt: Mapped[dict | None] = col(JSON)
    __table_args__ = (
        Link(["workspace_id", "website_id", "environment"],
             ["banks.workspace_id", "banks.website_id", "banks.environment"]),
        lineage("outcomes", "outcome_id"),
        Unique("outcome_id"),
        Unique("workspace_id", "website_id", "idempotency_key"),
        Check("environment IN ('test','live')"),
        Check("status IN ('pending','leased','retry','sent','dead') AND attempts >= 0"),
        Check("(status='leased') = (lease IS NOT NULL)"),
        Check("length(trim(idempotency_key)) > 0"),
        Index("outcome_outbox_due", "workspace_id", "status", "available_at"),
    )
