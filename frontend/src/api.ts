import { createClient } from "@supabase/supabase-js";
const url = import.meta.env.VITE_SUPABASE_URL || "";
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY || "";
export const local =
  import.meta.env.DEV &&
  url === location.origin &&
  location.hostname === "127.0.0.1";
export const auth =
  (local || /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(url)) &&
  key.startsWith("sb_publishable_")
    ? createClient(url, key, { auth: { flowType: "pkce" } }).auth
    : null;

export type Space = { id: string; name: string };
export type Sites = {
  role: string;
  audit_mode: string;
  preview_mode: string;
  sites: { id: string; domain: string }[];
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
export type Score = {
  audit_id: string;
  digest: string;
  domain: string;
  adapter: string;
  analyzed_at: string;
  data_mode: string;
  seo_score: number;
  pages_crawled: number;
  methodology: string;
  warnings: string[];
  metrics: { total_word_count: number };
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

const messages: Record<string, string> = {
  target_not_approved: "This domain is outside the approved crawl scope.",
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
};
export async function api<T>(path: string, body?: object): Promise<T> {
  const headers = new Headers();
  if (path !== "/preview/learning") {
    const session = (await auth?.getSession())?.data.session;
    if (!session) throw Error("Sign in again to continue.");
    headers.set("Authorization", "Bearer " + session.access_token);
  }
  if (body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    body: body ? JSON.stringify(body) : undefined,
    headers,
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(130000),
  });
  if (!response.ok) {
    const code = (await response.json().catch(() => ({}))).error_code;
    throw Error(
      messages[code] ||
        (response.status === 403
          ? "Access denied for this workspace or site."
          : response.status === 401
            ? "Your session expired. Sign in again."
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
