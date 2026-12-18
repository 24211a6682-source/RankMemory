"""Workspace rename/delete, website edit/remove, partial active uniqueness and RLS update policies."""
from alembic import op
import sqlalchemy as sa

revision = "0005_management"
down_revision = "0004_outcomes"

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
        op.execute("ALTER TABLE websites ADD COLUMN name VARCHAR(120)")
        op.execute("ALTER TABLE websites ADD CONSTRAINT ck_websites_name_nonempty "
                   "CHECK (name IS NULL OR length(trim(name)) > 0)")
        op.execute("ALTER TABLE websites DROP CONSTRAINT IF EXISTS websites_workspace_id_domain_key")
        op.execute("CREATE UNIQUE INDEX uq_websites_active_domain ON websites (workspace_id, domain) WHERE active")

        op.execute("GRANT UPDATE (name, active, updated_at) ON workspaces TO rankmemory_app")
        op.execute(
            f"CREATE POLICY manage_workspace ON workspaces FOR UPDATE TO rankmemory_app "
            f"USING (id={SPACE} AND owner_id={ACTOR}) WITH CHECK (id={SPACE} AND owner_id={ACTOR})"
        )
        op.execute("GRANT UPDATE (name, domain, active, updated_at) ON websites TO rankmemory_app")
        op.execute(
            f"CREATE POLICY manage_website ON websites FOR UPDATE TO rankmemory_app "
            f"USING ({ACCESS} AND {ADMIN}) WITH CHECK ({ACCESS} AND {ADMIN})"
        )
        op.execute("GRANT UPDATE (bank_id, updated_at) ON banks TO rankmemory_app")
        op.execute(
            f"CREATE POLICY manage_bank ON banks FOR UPDATE TO rankmemory_app "
            f"USING ({ACCESS} AND {ADMIN}) WITH CHECK ({ACCESS} AND {ADMIN})"
        )
        return

    with op.batch_alter_table("websites", recreate="always") as batch:
        batch.add_column(sa.Column("name", sa.String(length=120), nullable=True))
    conn = op.get_bind()
    indexes = conn.exec_driver_sql("PRAGMA index_list('websites')").fetchall()
    for _, idx_name, is_unique, origin, _ in indexes:
        if is_unique and origin == "u":
            cols = [r[2] for r in conn.exec_driver_sql(f"PRAGMA index_info('{idx_name}')").fetchall()]
            if cols == ["workspace_id", "domain"]:
                conn.exec_driver_sql(
                    "CREATE TABLE websites__new ("
                    "workspace_id CHAR(32) NOT NULL, "
                    "domain VARCHAR(253) NOT NULL, "
                    "name VARCHAR(120), "
                    "active BOOLEAN NOT NULL, "
                    "id CHAR(32) NOT NULL, "
                    "created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, "
                    "updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, "
                    "PRIMARY KEY (id), "
                    "UNIQUE (workspace_id, id), "
                    "FOREIGN KEY(workspace_id) REFERENCES workspaces (id), "
                    "CHECK (domain = lower(trim(domain)) AND length(domain) > 0))"
                )
                conn.exec_driver_sql(
                    "INSERT INTO websites__new (workspace_id, domain, name, active, id, created_at, updated_at) "
                    "SELECT workspace_id, domain, name, active, id, created_at, updated_at FROM websites"
                )
                conn.exec_driver_sql("DROP TABLE websites")
                conn.exec_driver_sql("ALTER TABLE websites__new RENAME TO websites")
                break
    op.create_index(
        "uq_websites_active_domain",
        "websites",
        ["workspace_id", "domain"],
        unique=True,
        sqlite_where=sa.text("active = 1"),
    )


def downgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("SET LOCAL search_path TO rankmemory, pg_catalog")
        op.execute("DROP POLICY IF EXISTS manage_bank ON banks")
        op.execute("REVOKE UPDATE ON banks FROM rankmemory_app")
        op.execute("DROP POLICY IF EXISTS manage_website ON websites")
        op.execute("REVOKE UPDATE ON websites FROM rankmemory_app")
        op.execute("DROP POLICY IF EXISTS manage_workspace ON workspaces")
        op.execute("REVOKE UPDATE ON workspaces FROM rankmemory_app")
        op.execute("DROP INDEX IF EXISTS uq_websites_active_domain")
        op.execute("ALTER TABLE websites DROP CONSTRAINT IF EXISTS ck_websites_name_nonempty")
        op.execute("ALTER TABLE websites DROP COLUMN IF EXISTS name")
        op.execute("ALTER TABLE websites ADD CONSTRAINT websites_workspace_id_domain_key UNIQUE (workspace_id, domain)")
        return

    op.drop_index("uq_websites_active_domain", table_name="websites")
    op.drop_column("websites", "name")
    op.create_index("uq_websites_workspace_domain", "websites", ["workspace_id", "domain"], unique=True)
