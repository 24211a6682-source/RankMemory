"""PostgreSQL private schema, default-deny privileges and tenant row policies."""
from alembic import op

revision = "0002_security"
down_revision = "0001_state"
TABLES = ("profiles", "workspaces", "memberships", "websites", "authorities",
          "analyses", "issues", "banks", "outbox", "activity", "recommendations",
          "experiments", "measurements")
ACTOR = "NULLIF(current_setting('rm.actor',true),'')::uuid"
SPACE = "NULLIF(current_setting('rm.workspace',true),'')::uuid"
OWNER = f"EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active AND w.owner_id={ACTOR})"
MEMBER = f"EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR})"
SCOPE = f"workspace_id={SPACE}"
ACCESS = f"{SCOPE} AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id={SPACE} AND w.active)"
ADMIN = f"({OWNER} OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR} AND m.role='admin'))"
ANALYST = f"({ADMIN} OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id={SPACE} AND m.user_id={ACTOR} AND m.role='analyst'))"


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
    op.execute("REVOKE ALL ON SCHEMA rankmemory FROM PUBLIC, anon, authenticated, service_role")
    op.execute("GRANT USAGE ON SCHEMA rankmemory TO rankmemory_app")
    for table in TABLES:
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role, rankmemory_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        # Without a selected workspace only the actor's own directory is visible.
        directory = f"EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=workspaces.id AND m.user_id={ACTOR})"
        read = {
            "profiles": f"id={ACTOR}",
            "workspaces": f"(id={SPACE} OR {SPACE} IS NULL) AND (owner_id={ACTOR} OR {directory})",
            "memberships": f"(({SCOPE} OR {SPACE} IS NULL) AND user_id={ACTOR}) OR ({SCOPE} AND owner_id={ACTOR})",
        }.get(table, ACCESS)
        op.execute(f"GRANT SELECT ON {table} TO rankmemory_app")
        op.execute(f"CREATE POLICY scoped_read ON {table} FOR SELECT TO rankmemory_app USING ({read})")
    for table, condition in {
        "profiles": f"id={ACTOR} AND active",
        "workspaces": f"id={SPACE} AND owner_id={ACTOR}",
        "memberships": f"{SCOPE} AND owner_id={ACTOR} AND user_id <> {ACTOR}",
        "websites": f"{ACCESS} AND {ADMIN}",
        "authorities": f"{ACCESS} AND {ADMIN} AND status='public' AND proof_ref IS NULL AND granted_by IS NULL",
        "banks": f"{ACCESS} AND {ADMIN}",
        "analyses": f"{ACCESS} AND {ANALYST} AND (environment='test' OR {ADMIN})",
        "issues": f"{ACCESS} AND {ANALYST}",
        "outbox": f"{ACCESS} AND {ANALYST} AND status='pending' AND attempts=0",
        "activity": f"{ACCESS} AND actor_id={ACTOR}",
    }.items():
        op.execute(f"GRANT INSERT ON {table} TO rankmemory_app")
        op.execute(f"CREATE POLICY scoped_insert ON {table} FOR INSERT TO rankmemory_app WITH CHECK ({condition})")
    op.execute("GRANT UPDATE (role, updated_at), DELETE ON memberships TO rankmemory_app")
    op.execute(f"CREATE POLICY manage ON memberships FOR UPDATE TO rankmemory_app "
               f"USING ({SCOPE} AND owner_id={ACTOR}) WITH CHECK ({SCOPE} AND owner_id={ACTOR} AND user_id <> {ACTOR})")
    op.execute(f"CREATE POLICY remove_member ON memberships FOR DELETE TO rankmemory_app USING ({SCOPE} AND owner_id={ACTOR})")
    # Synchronization is a separate trusted backend process. No client endpoint.
    op.execute("GRANT UPDATE (status,attempts,available_at,lease,error_code,updated_at) ON outbox TO rankmemory_app")
    op.execute(f"CREATE POLICY sync ON outbox FOR UPDATE TO rankmemory_app USING ({ACCESS} AND {ADMIN})")


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
    for table in TABLES:
        op.execute(f"REVOKE ALL ON {table} FROM rankmemory_app")
        for policy in ("scoped_read", "scoped_insert", "manage", "remove_member", "sync"):
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
    op.execute("REVOKE USAGE ON SCHEMA rankmemory FROM rankmemory_app")
