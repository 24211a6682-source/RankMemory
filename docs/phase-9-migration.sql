BEGIN;

-- Running upgrade 0002_security -> 0003_execution

SET LOCAL search_path TO rankmemory, pg_catalog;

ALTER TABLE recommendations ADD COLUMN analysis_id UUID;

ALTER TABLE recommendations ADD COLUMN plan_id UUID;

ALTER TABLE recommendations ADD COLUMN change_hash VARCHAR(64);

ALTER TABLE recommendations ADD CONSTRAINT fk_recommendations_analysis FOREIGN KEY(workspace_id, website_id, analysis_id) REFERENCES analyses (workspace_id, website_id, id);

CREATE TABLE approvals (
    recommendation_id UUID NOT NULL, 
    actor_id UUID NOT NULL, 
    decision VARCHAR(16) NOT NULL, 
    change_hash VARCHAR(64) NOT NULL, 
    reason VARCHAR(500) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE, 
    workspace_id UUID NOT NULL, 
    website_id UUID NOT NULL, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (decision IN ('approved','rejected')), 
    CHECK (length(change_hash) = 64), 
    CHECK (decision != 'approved' OR expires_at IS NOT NULL), 
    FOREIGN KEY(actor_id) REFERENCES profiles (id), 
    FOREIGN KEY(workspace_id, website_id, recommendation_id) REFERENCES recommendations (workspace_id, website_id, id), 
    UNIQUE (workspace_id, website_id, id)
);

CREATE INDEX approval_recommendation ON approvals (workspace_id, website_id, recommendation_id);

CREATE TABLE executions (
    recommendation_id UUID NOT NULL, 
    approval_id UUID NOT NULL, 
    experiment_id UUID NOT NULL, 
    actor_id UUID NOT NULL, 
    idempotency_key VARCHAR(128) NOT NULL, 
    connector VARCHAR(32) NOT NULL, 
    environment VARCHAR(16) NOT NULL, 
    change_hash VARCHAR(64) NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    before_state JSON NOT NULL, 
    after_state JSON NOT NULL, 
    receipt JSON NOT NULL, 
    rolled_back_by UUID, 
    rolled_back_at TIMESTAMP WITH TIME ZONE, 
    rollback_receipt JSON, 
    error_code VARCHAR(64), 
    workspace_id UUID NOT NULL, 
    website_id UUID NOT NULL, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (connector IN ('isolated_test') AND environment IN ('test')), 
    CHECK (status IN ('applied','failed','rolled_back')), 
    CHECK (length(change_hash) = 64 AND length(trim(idempotency_key)) > 0), 
    CHECK ((status = 'rolled_back') = (rolled_back_at IS NOT NULL AND rolled_back_by IS NOT NULL)), 
    FOREIGN KEY(actor_id) REFERENCES profiles (id), 
    FOREIGN KEY(rolled_back_by) REFERENCES profiles (id), 
    FOREIGN KEY(workspace_id, website_id, recommendation_id) REFERENCES recommendations (workspace_id, website_id, id), 
    FOREIGN KEY(workspace_id, website_id, approval_id) REFERENCES approvals (workspace_id, website_id, id), 
    FOREIGN KEY(workspace_id, website_id, experiment_id) REFERENCES experiments (workspace_id, website_id, id), 
    UNIQUE (approval_id), 
    UNIQUE (workspace_id, website_id, idempotency_key)
);

CREATE INDEX execution_history ON executions (workspace_id, website_id, created_at);

REVOKE ALL ON approvals FROM PUBLIC, anon, authenticated, service_role, rankmemory_app;

ALTER TABLE approvals ENABLE ROW LEVEL SECURITY;

ALTER TABLE approvals FORCE ROW LEVEL SECURITY;

GRANT SELECT ON approvals TO rankmemory_app;

CREATE POLICY scoped_read ON approvals FOR SELECT TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active));

REVOKE ALL ON executions FROM PUBLIC, anon, authenticated, service_role, rankmemory_app;

ALTER TABLE executions ENABLE ROW LEVEL SECURITY;

ALTER TABLE executions FORCE ROW LEVEL SECURITY;

GRANT SELECT ON executions TO rankmemory_app;

CREATE POLICY scoped_read ON executions FOR SELECT TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active));

GRANT INSERT ON recommendations TO rankmemory_app;

CREATE POLICY scoped_insert ON recommendations FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND ((EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='analyst')) AND status='proposed');

GRANT UPDATE (status, updated_at) ON recommendations TO rankmemory_app;

CREATE POLICY manage_recommendations ON recommendations FOR UPDATE TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND ((EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='analyst'))) WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND ((EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) OR (((EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='analyst')) AND status='expired')));

GRANT INSERT ON approvals TO rankmemory_app;

CREATE POLICY scoped_insert ON approvals FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) AND actor_id=NULLIF(current_setting('rm.actor',true),'')::uuid);

GRANT INSERT ON experiments TO rankmemory_app;

CREATE POLICY scoped_insert ON experiments FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')));

GRANT UPDATE (status, updated_at) ON experiments TO rankmemory_app;

CREATE POLICY manage_experiments ON experiments FOR UPDATE TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin'))) WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')));

GRANT INSERT ON executions TO rankmemory_app;

CREATE POLICY scoped_insert ON executions FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) AND actor_id=NULLIF(current_setting('rm.actor',true),'')::uuid);

GRANT UPDATE (status, rolled_back_by, rolled_back_at, rollback_receipt, error_code, updated_at) ON executions TO rankmemory_app;

CREATE POLICY manage_executions ON executions FOR UPDATE TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin'))) WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')));

GRANT UPDATE (status, proof_ref, verified_at, expires_at, granted_by, updated_at) ON authorities TO rankmemory_app;

CREATE POLICY owner_authority ON authorities FOR UPDATE TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid)) WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) AND (status='revoked' OR (status='authorized' AND granted_by=NULLIF(current_setting('rm.actor',true),'')::uuid)));

UPDATE rankmemory.alembic_version SET version_num='0003_execution' WHERE rankmemory.alembic_version.version_num = '0002_security';

COMMIT;

