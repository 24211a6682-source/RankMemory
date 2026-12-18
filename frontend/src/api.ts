const rawApiBase = (import.meta.env.VITE_API_BASE_URL || "").trim();
if (
  rawApiBase &&
  !/^https:\/\/[a-z0-9.-]+(?::\d+)?$/i.test(rawApiBase)
) {
  throw Error("VITE_API_BASE_URL must be an HTTPS origin without a path.");
}
export const apiBase = rawApiBase;

export type DemoSession = {
  access_token: string;
  token_type: "bearer";
  expires_at: number;
  mode: "demo";
  restricted: boolean;
  environment: "test";
};

let activeSession: DemoSession | null = null;
let inflightSession: Promise<DemoSession> | null = null;

export async function ensureDemoSession(force = false): Promise<DemoSession> {
  const now = Math.floor(Date.now() / 1000);
  if (!force && activeSession && activeSession.expires_at - 60 > now) {
    return activeSession;
  }
  if (!force && inflightSession) return inflightSession;
  inflightSession = (async () => {
    const response = await fetch(apiBase + "/api/v1/demo-session", {
      method: "POST",
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(60000),
    });
    if (!response.ok) {
      const code = (await response.json().catch(() => ({}))).error_code;
      throw Error(
        messages[code] || "Unable to establish restricted demo session.",
      );
    }
    const session = (await response.json()) as DemoSession;
    activeSession = session;
    return session;
  })();
  try {
    return await inflightSession;
  } finally {
    inflightSession = null;
  }
}

export type Space = { id: string; name: string };
export type WorkspaceSummary = {
  id: string;
  name: string;
  websites_count: number;
  audits_count: number;
  recommendations_count: number;
  executions_count: number;
  outcomes_count: number;
};
export type WebsiteSummary = {
  id: string;
  domain: string;
  name: string | null;
  audits_count: number;
  recommendations_count: number;
  executions_count: number;
  outcomes_count: number;
};
export type Sites = {
  role: string;
  audit_mode: string;
  preview_mode: string;
  sites: { id: string; domain: string; name?: string }[];
};
export type HistoryItem = {
  id: string;
  observed_at: string;
  score: number;
  mode: string;
  sync_status: string | null;
};
export type Memory = {
  kind: string;
  mode: string;
  date: string | null;
  reference: string | null;
  text: string;
};
export type Issue = {
  issue_id: string;
  affected_url: string;
  severity: string;
  title: string;
  evidence: string;
  extracted_value: unknown;
};
export type PageSummary = {
  url: string;
  is_homepage: boolean;
  status_code: number;
  response_time_ms: number;
  title: string | null;
  title_length: number;
  meta_description_length: number;
  canonical_url: string | null;
  word_count: number;
  images_missing_alt: number;
  has_json_ld: boolean;
};
export type TechnicalSummary = {
  https_enabled?: boolean | null;
  mobile_viewport_present?: boolean | null;
  robots_txt?: {
    exists?: boolean | null;
    allows_indexing?: boolean | null;
    evidence?: string | null;
  } | null;
  sitemap_xml?: {
    exists?: boolean | null;
    url?: string | null;
    url_count?: number | null;
  } | null;
  broken_links_count?: number;
};
export type Score = {
  audit_id: string;
  digest: string;
  domain: string;
  adapter: string;
  analyzed_at: string;
  data_mode: string;
  seo_score: number;
  pages_crawled: number;
  pages_discovered?: number;
  methodology: string;
  warnings: string[];
  metrics: { total_word_count: number };
  technical?: TechnicalSummary;
  pages?: PageSummary[];
  issues: Issue[];
  citations: {
    citation_rate: number | null;
    queries_tested_count: number | null;
  };
  keywords: {
    keyword: string;
    frequency: number;
    current_rank: number | null;
    search_intent: string;
  }[];
  sources: {
    module: string;
    provider: string;
    status: string;
    origin: string;
    notes: string;
  }[];
};
export type Plan = {
  audit_id: string;
  digest: string;
  model: string;
  actions: {
    action_id: string;
    priority: string;
    finding: { id: string; page: string };
    advice: string;
    rationale: string;
    experiments: { id: string }[];
  }[];
};
type Decision = {
  action: "test" | "avoid" | "gather";
  experiment: string;
  reason: string;
};
export type Run = {
  recorded: string;
  model: string;
  audit: { page: string };
  cases: { proposal: string; issue: string }[];
  reasons: Record<string, string>;
  synthetic_history: Record<string, { evidence: string }>;
  arms: {
    arm: "none" | "direct" | "hindsight";
    error?: string;
    decisions?: Decision[];
  }[];
};
export type AuthorityState = {
  status: string;
  proof_ref: string | null;
  verified_at: string | null;
  expires_at: string | null;
  granted_by: string | null;
  can_execute: boolean;
  adapter: string;
};
export type ChangePreview = {
  connector: string;
  operation: string;
  target_url: string;
  selector: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  before_html: string;
  after_html: string;
  reversible: boolean;
  rules_version: string;
};
export type ApprovalRecord = {
  approval_id: string;
  recommendation_id: string;
  actor_id: string;
  decision: "approved" | "rejected";
  change_hash: string;
  reason: string;
  expires_at: string | null;
  created_at: string;
};
export type ExecutionRecord = {
  execution_id: string;
  recommendation_id: string;
  approval_id: string;
  experiment_id: string;
  actor_id: string;
  idempotency_key: string;
  connector: string;
  environment: string;
  change_hash: string;
  status: "applied" | "failed" | "rolled_back";
  before_state: Record<string, unknown>;
  after_state: Record<string, unknown>;
  receipt: Record<string, unknown>;
  rolled_back_by: string | null;
  rolled_back_at: string | null;
  rollback_receipt: Record<string, unknown> | null;
  created_at: string;
  replayed?: boolean;
};
export type PlanActionItem = {
  recommendation_id: string;
  plan_id: string | null;
  analysis_id: string | null;
  issue_id: string;
  status: "proposed" | "approved" | "rejected" | "expired";
  change_hash: string | null;
  created_at: string;
  proposal: {
    issue_id: string;
    issue_title: string;
    affected_url: string;
    priority: string;
    model: string;
    history?: string;
    advice: string;
    rationale: string;
    experiments?: { kind: string; id: string; page: string; origin: string }[];
    change: ChangePreview;
  };
  approval: ApprovalRecord | null;
  execution: ExecutionRecord | null;
};
export type OutcomeMetrics = {
  seo_score?: number | null;
  average_search_position?: number | null;
  organic_clicks?: number | null;
  citation_rate?: number | null;
};
export type OutcomeRecord = {
  outcome_id: string;
  experiment_id: string;
  execution_id: string;
  actor_id: string;
  classification: "improved" | "degraded" | "unchanged" | "inconclusive";
  hindsight_outcome: "positive" | "negative" | "neutral" | "inconclusive";
  implemented_at: string;
  evaluated_at: string;
  metrics_before: OutcomeMetrics;
  metrics_after: OutcomeMetrics;
  evidence: string;
  source: string;
  data_mode: "synthetic" | "live";
  measurement_verified: boolean;
  causality_verified: boolean;
  document_id: string;
  created_at: string;
  outbox: {
    outbox_id: string;
    status: "pending" | "leased" | "retry" | "sent" | "dead";
    attempts: number;
    available_at: string;
    error_code: string | null;
    receipt: { bank_id?: string; document_id?: string; retained_at?: string } | null;
  } | null;
};
export type ExecutionHistory = {
  executions: ExecutionRecord[];
  approvals: ApprovalRecord[];
  audit_trail: {
    id: string;
    event: string;
    actor_id: string;
    resource_id: string;
    created_at: string;
  }[];
};

const messages: Record<string, string> = {
  target_not_approved: "The crawler rejected this target. Check the website hostname and server configuration.",
  target_not_configured: "The server needs an approved audit target.",
  fixture_not_available:
    "This server is in mock mode. Only the AcmeCloud fixture is available.",
  analysis_conflict:
    "This record already exists or conflicts with stored data.",
  recall_unavailable:
    "Hindsight recall is unavailable. No replacement records were used.",
  real_audit_requires_groq_without_history:
    "Real audit previews require Groq mode.",
  producer_configuration: "The analyzer is not configured.",
  https_origin_required: "Enter an HTTPS origin without a path, port or query.",
  execution_not_authorized:
    "Website ownership proof and owner execution authorization are required before applying or rolling back changes.",
  change_hash_mismatch:
    "The change hash no longer matches the stored preview. Refresh and review again.",
  recommendation_expired: "This recommendation expired when a newer plan was created.",
  decision_already_recorded: "An immutable approval or rejection has already been recorded.",
  approval_already_consumed: "This approval was already executed.",
  approval_expired: "This approval expired. Generate a new action plan to review again.",
  approval_rejected: "Rejected recommendations cannot be executed.",
  idempotency_conflict: "This idempotency key was already used for another approval.",
  change_not_executable: "This advisory finding has no reversible isolated-test operation.",
  execution_not_rollbackable: "Only applied executions can be rolled back.",
  proof_ref_required: "Enter a non-empty ownership or test-sandbox proof reference.",
  outcome_already_recorded: "An outcome has already been recorded for this experiment.",
  execution_not_measurable: "Only applied or rolled-back executions can record outcomes.",
  evaluation_precedes_execution: "Evaluation timestamp cannot be earlier than execution.",
  invalid_outcome: "Check metric ranges and ensure evidence and source are filled.",
  demo_session_unavailable: "Restricted demo session is currently unavailable.",
  website_has_history:
    "Websites with recorded audits cannot change domain; update the display label or add a new site.",
};
export async function api<T>(
  path: string,
  body?: object,
  method?: "GET" | "POST" | "PATCH" | "DELETE",
): Promise<T> {
  const effectiveMethod = method || (body ? "POST" : "GET");
  const send = async (forceRefresh = false) => {
    const headers = new Headers();
    if (path !== "/preview/learning") {
      const session = await ensureDemoSession(forceRefresh);
      headers.set("Authorization", "Bearer " + session.access_token);
    }
    if (body) headers.set("Content-Type", "application/json");
    return fetch(apiBase + path, {
      method: effectiveMethod,
      body: body ? JSON.stringify(body) : undefined,
      headers,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(130000),
    });
  };
  let response = await send(false);
  if (response.status === 401 && path !== "/preview/learning") {
    response = await send(true);
  }
  if (!response.ok) {
    const code = (await response.json().catch(() => ({}))).error_code;
    throw Error(
      messages[code] ||
        (response.status === 403
          ? "Access denied for this workspace or site."
          : response.status === 401
            ? "Demo session expired and could not be renewed."
            : response.status === 409
              ? "This record already exists or conflicts with stored data."
              : code?.replaceAll("_", " ") || "Request failed. Try again."),
    );
  }
  return response.json();
}
export const date = (value?: string | null) =>
  value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Date unavailable";
