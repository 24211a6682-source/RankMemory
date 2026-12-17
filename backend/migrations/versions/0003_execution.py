"""Controlled execution, immutable approvals and tenant RLS policies."""
from alembic import op
import sqlalchemy as sa

revision = "0003_execution"
down_revision = "0002_security"

ACTOR = "NULLIF(current_setting('rm.actor',true),'')::uuid"
SPACE = "NULLIF(current_setting('rm.workspace',true),'')::uuid"
OWNER = f"EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active AND w.owner_id={ACTOR})"
SCOPE = f"workspace_id={SPACE}"
ACCESS = f"{SCOPE} AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active)"
ADMIN = f"({OWNER} OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR} AND m.role='admin'))"
ANALYST = f"({ADMIN} OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR} AND m.role='analyst'))"


def upgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
    with op.batch_alter_table("recommendations") as batch:
        batch.add_column(sa.Column("analysis_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("plan_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("change_hash", sa.String(length=64), nullable=True))
        batch.create_foreign_key(
            "fk_recommendations_analysis",
            "analyses",
            ["workspace_id", "website_id", "analysis_id"],
            ["workspace_id", "website_id", "id"],
        )

    op.create_table(
        "approvals",
        sa.Column("recommendation_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("change_hash", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("website_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("decision IN ('approved','rejected')"),
        sa.CheckConstraint("length(change_hash) = 64"),
        sa.CheckConstraint("decision != 'approved' OR expires_at IS NOT NULL"),
        sa.ForeignKeyConstraint(["actor_id"], ["profiles.id"]),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "recommendation_id"],
            ["recommendations.workspace_id", "recommendations.website_id", "recommendations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "website_id", "id"),
    )
    op.create_index("approval_recommendation", "approvals", ["workspace_id", "website_id", "recommendation_id"])

    op.create_table(
        "executions",
        sa.Column("recommendation_id", sa.Uuid(), nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("connector", sa.String(length=32), nullable=False),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("change_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("before_state", sa.JSON(), nullable=False),
        sa.Column("after_state", sa.JSON(), nullable=False),
        sa.Column("receipt", sa.JSON(), nullable=False),
        sa.Column("rolled_back_by", sa.Uuid(), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rollback_receipt", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("website_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("connector IN ('isolated_test') AND environment IN ('test')"),
        sa.CheckConstraint("status IN ('applied','failed','rolled_back')"),
        sa.CheckConstraint("length(change_hash) = 64 AND length(trim(idempotency_key)) > 0"),
        sa.CheckConstraint("(status = 'rolled_back') = (rolled_back_at IS NOT NULL AND rolled_back_by IS NOT NULL)"),
        sa.ForeignKeyConstraint(["actor_id"], ["profiles.id"]),
        sa.ForeignKeyConstraint(["rolled_back_by"], ["profiles.id"]),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "recommendation_id"],
            ["recommendations.workspace_id", "recommendations.website_id", "recommendations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "approval_id"],
            ["approvals.workspace_id", "approvals.website_id", "approvals.id"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "website_id", "experiment_id"],
            ["experiments.workspace_id", "experiments.website_id", "experiments.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("approval_id"),
        sa.UniqueConstraint("workspace_id", "website_id", "idempotency_key"),
    )
    op.create_index("execution_history", "executions", ["workspace_id", "website_id", "created_at"])

    if not pg:
        return

    for table in ("approvals", "executions"):
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role, rankmemory_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"GRANT SELECT ON {table} TO rankmemory_app")
        op.execute(f"CREATE POLICY scoped_read ON {table} FOR SELECT TO rankmemory_app USING ({ACCESS})")

    op.execute("GRANT INSERT ON recommendations TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON recommendations FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ANALYST} AND status='proposed')")
    op.execute("GRANT UPDATE (status, updated_at) ON recommendations TO rankmemory_app")
    op.execute(f"CREATE POLICY manage_recommendations ON recommendations FOR UPDATE TO rankmemory_app "
               f"USING ({ACCESS} AND {ANALYST}) "
               f"WITH CHECK ({ACCESS} AND ({ADMIN} OR ({ANALYST} AND status='expired')))")

    # Approvals are strictly append-only (no UPDATE or DELETE grants).
    op.execute("GRANT INSERT ON approvals TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON approvals FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ADMIN} AND actor_id={ACTOR})")

    op.execute("GRANT INSERT ON experiments TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON experiments FOR INSERT TO rankmemory_app WITH CHECK ({ACCESS} AND {ADMIN})")
    op.execute("GRANT UPDATE (status, updated_at) ON experiments TO rankmemory_app")
    op.execute(f"CREATE POLICY manage_experiments ON experiments FOR UPDATE TO rankmemory_app "
               f"USING ({ACCESS} AND {ADMIN}) WITH CHECK ({ACCESS} AND {ADMIN})")

    op.execute("GRANT INSERT ON executions TO rankmemory_app")
    op.execute(f"CREATE POLICY scoped_insert ON executions FOR INSERT TO rankmemory_app "
               f"WITH CHECK ({ACCESS} AND {ADMIN} AND actor_id={ACTOR})")
    op.execute("GRANT UPDATE (status, rolled_back_by, rolled_back_at, rollback_receipt, error_code, updated_at) "
               "ON executions TO rankmemory_app")
    op.execute(f"CREATE POLICY manage_executions ON executions FOR UPDATE TO rankmemory_app "
               f"USING ({ACCESS} AND {ADMIN}) WITH CHECK ({ACCESS} AND {ADMIN})")

    # Owner-only authority promotion/revocation with proof validation.
    op.execute("GRANT UPDATE (status, proof_ref, verified_at, expires_at, granted_by, updated_at) "
               "ON authorities TO rankmemory_app")
    op.execute(f"CREATE POLICY owner_authority ON authorities FOR UPDATE TO rankmemory_app "
               f"USING ({ACCESS} AND {OWNER}) WITH CHECK ({ACCESS} AND {OWNER} AND "
               f"(status='revoked' OR (status='authorized' AND granted_by={ACTOR})))")


def downgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
        op.execute("DROP POLICY IF EXISTS owner_authority ON authorities")
        op.execute("REVOKE UPDATE ON authorities FROM rankmemory_app")
        for table, policy in (
            ("executions", "manage_executions"),
            ("experiments", "manage_experiments"),
            ("recommendations", "manage_recommendations"),
        ):
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
            op.execute(f"REVOKE INSERT, UPDATE ON {table} FROM rankmemory_app")
            op.execute(f"DROP POLICY IF EXISTS scoped_insert ON {table}")
        op.execute("REVOKE INSERT ON approvals FROM rankmemory_app")
        op.execute("DROP POLICY IF EXISTS scoped_insert ON approvals")
        for table in ("executions", "approvals"):
            op.execute(f"REVOKE ALL ON {table} FROM rankmemory_app")
            op.execute(f"DROP POLICY IF EXISTS scoped_read ON {table}")
    op.drop_index("execution_history", table_name="executions")
    op.drop_table("executions")
    op.drop_index("approval_recommendation", table_name="approvals")
    op.drop_table("approvals")
    with op.batch_alter_table("recommendations") as batch:
        batch.drop_constraint("fk_recommendations_analysis", type_="foreignkey")
        batch.drop_column("change_hash")
        batch.drop_column("plan_id")
        batch.drop_column("analysis_id")
