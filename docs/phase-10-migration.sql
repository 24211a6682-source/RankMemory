BEGIN;

-- Running upgrade 0003_execution -> 0004_outcomes

SET LOCAL search_path TO rankmemory, pg_catalog;

ALTER TABLE executions ADD CONSTRAINT uq_executions_site_id UNIQUE (workspace_id, website_id, id);

CREATE TABLE outcomes (
    experiment_id UUID NOT NULL, 
    execution_id UUID NOT NULL, 
    actor_id UUID NOT NULL, 
    classification VARCHAR(16) NOT NULL, 
    hindsight_outcome VARCHAR(16) NOT NULL, 
    implemented_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    evaluated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    metrics_before JSON NOT NULL, 
    metrics_after JSON NOT NULL, 
    evidence VARCHAR(1000) NOT NULL, 
    source VARCHAR(200) NOT NULL, 
    data_mode VARCHAR(16) NOT NULL, 
    measurement_verified BOOLEAN NOT NULL, 
    causality_verified BOOLEAN NOT NULL, 
    document_id VARCHAR(64) NOT NULL, 
    workspace_id UUID NOT NULL, 
    website_id UUID NOT NULL, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (classification IN ('improved','degraded','unchanged','inconclusive')), 
    CHECK (hindsight_outcome IN ('positive','negative','neutral','inconclusive')), 
    CHECK (data_mode IN ('synthetic','live')), 
    CHECK (evaluated_at >= implemented_at), 
    CHECK (length(trim(evidence)) > 0 AND length(trim(source)) > 0 AND length(document_id) = 64), 
    CHECK (NOT measurement_verified AND NOT causality_verified), 
    FOREIGN KEY(actor_id) REFERENCES profiles (id), 
    FOREIGN KEY(workspace_id, website_id, experiment_id) REFERENCES experiments (workspace_id, website_id, id), 
    FOREIGN KEY(workspace_id, website_id, execution_id) REFERENCES executions (workspace_id, website_id, id), 
    UNIQUE (experiment_id), 
    UNIQUE (workspace_id, website_id, id)
);

CREATE INDEX outcome_history ON outcomes (workspace_id, website_id, evaluated_at);

CREATE TABLE outcome_outbox (
    environment VARCHAR(16) NOT NULL, 
    outcome_id UUID NOT NULL, 
    idempotency_key VARCHAR(128) NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    attempts INTEGER NOT NULL, 
    available_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    lease UUID, 
    error_code VARCHAR(64), 
    receipt JSON, 
    workspace_id UUID NOT NULL, 
    website_id UUID NOT NULL, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (environment IN ('test','live')), 
    CHECK (status IN ('pending','leased','retry','sent','dead') AND attempts >= 0), 
    CHECK ((status='leased') = (lease IS NOT NULL)), 
    CHECK (length(trim(idempotency_key)) > 0), 
    FOREIGN KEY(workspace_id, website_id, environment) REFERENCES banks (workspace_id, website_id, environment), 
    FOREIGN KEY(workspace_id, website_id, outcome_id) REFERENCES outcomes (workspace_id, website_id, id), 
    UNIQUE (outcome_id), 
    UNIQUE (workspace_id, website_id, idempotency_key)
);

CREATE INDEX outcome_outbox_due ON outcome_outbox (workspace_id, status, available_at);

REVOKE ALL ON outcomes FROM PUBLIC, anon, authenticated, service_role, rankmemory_app;

ALTER TABLE outcomes ENABLE ROW LEVEL SECURITY;

ALTER TABLE outcomes FORCE ROW LEVEL SECURITY;

GRANT SELECT ON outcomes TO rankmemory_app;

CREATE POLICY scoped_read ON outcomes FOR SELECT TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active));

REVOKE ALL ON outcome_outbox FROM PUBLIC, anon, authenticated, service_role, rankmemory_app;

ALTER TABLE outcome_outbox ENABLE ROW LEVEL SECURITY;

ALTER TABLE outcome_outbox FORCE ROW LEVEL SECURITY;

GRANT SELECT ON outcome_outbox TO rankmemory_app;

CREATE POLICY scoped_read ON outcome_outbox FOR SELECT TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active));

GRANT INSERT ON measurements TO rankmemory_app;

CREATE POLICY scoped_insert ON measurements FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) AND NOT verified);

GRANT INSERT ON outcomes TO rankmemory_app;

CREATE POLICY scoped_insert ON outcomes FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) AND actor_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND data_mode='synthetic' AND NOT measurement_verified AND NOT causality_verified);

GRANT INSERT ON outcome_outbox TO rankmemory_app;

CREATE POLICY scoped_insert ON outcome_outbox FOR INSERT TO rankmemory_app WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')) AND environment='test' AND status='pending' AND attempts=0);

GRANT UPDATE (status, attempts, available_at, lease, error_code, receipt, updated_at) ON outcome_outbox TO rankmemory_app;

CREATE POLICY sync ON outcome_outbox FOR UPDATE TO rankmemory_app USING (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin'))) WITH CHECK (workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active) AND (EXISTS (SELECT 1 FROM workspaces w WHERE w.id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND w.active AND w.owner_id=NULLIF(current_setting('rm.actor',true),'')::uuid) OR EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=NULLIF(current_setting('rm.workspace',true),'')::uuid AND m.user_id=NULLIF(current_setting('rm.actor',true),'')::uuid AND m.role='admin')));

UPDATE rankmemory.alembic_version SET version_num='0004_outcomes' WHERE rankmemory.alembic_version.version_num = '0003_execution';

COMMIT;

