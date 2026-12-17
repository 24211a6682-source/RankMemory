"""Outcome measurement, classification and durable Hindsight outcome outbox."""
from alembic import op
import sqlalchemy as sa

revision = "0004_outcomes"
down_revision = "0003_execution"

ACTOR = "NULLIF(current_setting('rm.actor',true),'')::uuid"
SPACE = "NULLIF(current_setting('rm.workspace',true),'')::uuid"
OWNER = f"EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active AND w.owner_id={ACTOR})"
SCOPE = f"workspace_id={SPACE}"
ACCESS = f"{SCOPE} AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active)"
ADMIN = f"({OWNER} OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR} AND m.role='admin'))"


def upgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")

    op.create_unique_constraint("uq_executions_site_id", "executions", ["workspace_id", "website_id", "id"]) if pg else None
    if not pg:
        with op.batch_alter_table("executions") as batch:
            batch.create_unique_constraint("uq_executions_site_id", ["workspace_id", "website_id", "id"])

    op.create_table(
        "outcomes",
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("execution_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("classification", sa.String(length=16), nullable=False),
        sa.Column("hindsight_outcome", sa.String(length=16), nullable=False),
        sa.Column("implemented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metrics_before", sa.JSON(), nullable=False),
        sa.Column("metrics_after", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.String(length=1000), nullable=False),
        sa.Column("source", sa.String(length=200), nullable=False),
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("measurement_verified", sa.Boolean(), nullable=False),
        sa.Column("causality_verified", sa.Boolean(), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("website_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("classification IN ('improved','degraded','unchanged','inconclusive')"),
        sa.CheckConstraint("hindsight_outcome IN ('positive','negative','neutral','inconclusive')"),
        sa.CheckConstraint("data_mode IN ('synthetic','live')"),
        sa.CheckConstraint("evaluated_at >= implemented_at"),
        sa.CheckConstraint("length(trim(evidence)) > 0 AND length(trim(source)) > 0 AND length(document_id) = 64"),
        sa.CheckConstraint("NOT measurement_verified AND NOT causality_verified"),
        sa.ForeignKeyConstraint(["actor_id"], ["profiles.id"]),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "experiment_id"],
            ["experiments.workspace_id", "experiments.website_id", "experiments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "execution_id"],
            ["executions.workspace_id", "executions.website_id", "executions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("experiment_id"),
        sa.UniqueConstraint("workspace_id", "website_id", "id"),
    )
    op.create_index("outcome_history", "outcomes", ["workspace_id", "website_id", "evaluated_at"])

    op.create_table(
        "outcome_outbox",
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("outcome_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("lease", sa.Uuid(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("receipt", sa.JSON(), nullable=True),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("website_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("environment IN ('test','live')"),
        sa.CheckConstraint("status IN ('pending','leased','retry','sent','dead') AND attempts >= 0"),
        sa.CheckConstraint("(status='leased') = (lease IS NOT NULL)"),
        sa.CheckConstraint("length(trim(idempotency_key)) > 0"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "environment"],
            ["banks.workspace_id", "banks.website_id", "banks.environment"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "outcome_id"],
            ["outcomes.workspace_id", "outcomes.website_id", "outcomes.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("outcome_id"),
        sa.UniqueConstraint("workspace_id", "website_id", "idempotency_key"),
    )
    op.create_index("outcome_outbox_due", "outcome_outbox", ["workspace_id", "status", "available_at"])

    if not pg:
        return

    for table in ("outcomes", "outcome_outbox"):
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role, rankmemory_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"GRANT SELECT ON {table} TO rankmemory_app")
        op.execute(f"CREATE POLICY scoped_read ON {table} FOR SELECT TO rankmemory_app USING ({ACCESS})")

    op.execute("GRANT INSERT ON measurements TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON measurements FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ADMIN} AND NOT verified)")

    op.execute("GRANT INSERT ON outcomes TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON outcomes FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ADMIN} AND actor_id={ACTOR} AND data_mode='synthetic' "
               f"AND NOT measurement_verified AND NOT causality_verified)")

    op.execute("GRANT INSERT ON outcome_outbox TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON outcome_outbox FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ADMIN} AND environment='test' AND status='pending' AND attempts=0)")
    op.execute("GRANT UPDATE (status, attempts, available_at, lease, error_code, receipt, updated_at) "
               "ON outcome_outbox TO rankmemory_app")
    op.execute(f"CREATE POLICY sync ON outcome_outbox FOR UPDATE TO rankmemory_app "
               f"USING ({ACCESS} AND {ADMIN}) WITH CHECK ({ACCESS} AND {ADMIN})")


def downgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
        op.execute("DROP POLICY IF EXISTS sync ON outcome_outbox")
        op.execute("DROP POLICY IF EXISTS scoped_insert ON outcome_outbox")
        op.execute("DROP POLICY IF EXISTS scoped_insert ON outcomes")
        op.execute("DROP POLICY IF EXISTS scoped_insert ON measurements")
        op.execute("REVOKE INSERT ON measurements FROM rankmemory_app")
        for table in ("outcome_outbox", "outcomes"):
            op.execute(f"REVOKE ALL ON {table} FROM rankmemory_app")
            op.execute(f"DROP POLICY IF EXISTS scoped_read ON {table}")
    op.drop_index("outcome_outbox_due", table_name="outcome_outbox")
    op.drop_table("outcome_outbox")
    op.drop_index("outcome_history", table_name="outcomes")
    op.drop_table("outcomes")
    if pg:
        op.drop_constraint("uq_executions_site_id", "executions", type_="unique")
    else:
        with op.batch_alter_table("executions") as batch:
            batch.drop_constraint("uq_executions_site_id", type_="unique")
