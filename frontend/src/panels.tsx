import { ComparisonResults, type Comparison } from "./intelligence";
import { CrawlCoverageChart, ScoreGauge, ScoreTrendChart } from "./charts";
import {
  SpotlightCard,
  CountUp,
  AnimatedList,
  AnimatedListItem,
} from "./effects";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  FileText,
  TriangleAlert,
  Quote,
  ChevronDown,
  Database,
  Sparkles,
  History,
  Check,
  X,
  Play,
  RotateCcw,
  ShieldCheck,
  Gauge,
} from "lucide-react";
import {
  api,
  date,
  type AuthorityState,
  type ExecutionHistory,
  type OutcomeMetrics,
  type OutcomeRecord,
  type PlanActionItem,
  type Score,
  type HistoryItem,
  type Memory,
  type Run,
} from "./api";
import { Note, Busy, Badge } from "./status";

const pretty = (text: string) => text.replaceAll("_", " ");
export function Overview({
  score: s,
  next,
}: {
  score: Score;
  next: () => void;
}) {
  const [filter, set] = useState("all");
  const top = Math.max(1, ...s.keywords.map((k) => k.frequency));
  const issues = s.issues.filter(
    (i) => filter === "all" || filter === i.severity,
  );
  const rate = s.citations.citation_rate;
  const highCount = s.issues.filter((i) => i.severity === "high").length;

  return (
    <div className="bento-grid">
      <CrawlCoverageChart
        pages={s.pages}
        pagesDiscovered={s.pages_discovered}
        issues={s.issues}
        technical={s.technical}
      />
      <ScoreGauge
        score={s.seo_score}
        methodology={s.methodology}
        issues={s.issues}
        pagesCrawled={s.pages_crawled}
        sitemapCount={s.technical?.sitemap_xml?.url_count}
        adapter={s.adapter}
      />

      <SpotlightCard className="bento-card span-3 kpi-card kpi-focal">
        <div className="kpi-head">
          <span>
            <Gauge />
            SEO health
          </span>
          <span className="kpi-chip">
            {s.seo_score >= 85 ? "Strong" : s.seo_score >= 65 ? "Fair" : "Needs work"}
          </span>
        </div>
        <strong className="kpi-val">
          <CountUp value={s.seo_score} suffix="/100" />
        </strong>
        <p>Weighted · {s.methodology}</p>
      </SpotlightCard>

      <SpotlightCard className="bento-card span-3 kpi-card">
        <div className="kpi-head">
          <span>
            <FileText />
            Pages analyzed
          </span>
          <span className="kpi-chip cyan">
            {s.pages_discovered ? `${s.pages_discovered} found` : "HTML"}
          </span>
        </div>
        <strong className="kpi-val">
          <CountUp value={s.pages_crawled} />
        </strong>
        <p>{s.metrics.total_word_count.toLocaleString()} words extracted</p>
      </SpotlightCard>

      <SpotlightCard className="bento-card span-3 kpi-card">
        <div className="kpi-head">
          <span>
            <TriangleAlert />
            Issues found
          </span>
          <span className={"kpi-chip " + (highCount ? "err" : "warn")}>
            {highCount} high
          </span>
        </div>
        <strong className="kpi-val">
          <CountUp value={s.issues.length} />
        </strong>
        <p>Evidence-verified checks</p>
      </SpotlightCard>

      <SpotlightCard className="bento-card span-3 kpi-card">
        <div className="kpi-head">
          <span>
            <Quote />
            AI citation rate
          </span>
          <span className="kpi-chip">
            {rate == null ? "Unmeasured" : "Tested"}
          </span>
        </div>
        <strong className="kpi-val">
          {rate == null ? "—" : <CountUp value={100 * rate} decimals={1} suffix="%" />}
        </strong>
        <p>
          {rate == null
            ? "External LLM probe disabled"
            : s.citations.queries_tested_count + " queries checked"}
        </p>
      </SpotlightCard>

      {s.warnings.map((w) => (
        <div className="span-12" key={w}>
          <Note>{w}</Note>
        </div>
      ))}

      <section className="bento-card span-7">
        <div className="card-head">
          <div>
            <h2>Audit findings</h2>
            <p>Prioritized on-page and technical evidence</p>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <select
              className="pill-select"
              aria-label="Severity filter"
              value={filter}
              onChange={(e) => set(e.target.value)}
            >
              <option value="all">All priorities</option>
              {["high", "medium", "low"].map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>
          </div>
        </div>
        {!issues.length && (
          <div className="empty-viz">
            <p>No findings match the selected severity filter.</p>
          </div>
        )}
        <AnimatedList>
          {issues.map((i, idx) => (
            <AnimatedListItem
              key={i.issue_id + i.affected_url}
              index={idx}
              className="finding-row"
            >
              <details>
                <summary>
                  <span className={"pill " + i.severity}>{i.severity}</span>
                  <span className="min-w-0">
                    <strong>{i.title}</strong>
                    <small className="block truncate">{i.affected_url}</small>
                  </span>
                  <ChevronDown className="ml-auto shrink-0" />
                </summary>
                <p>{i.evidence}</p>
                <code>{i.issue_id}</code>
              </details>
            </AnimatedListItem>
          ))}
        </AnimatedList>
        <button className="secondary-pill mt-4" onClick={next}>
          Review in Intelligence <ArrowUpRight />
        </button>
      </section>

      <section className="bento-card span-5">
        <div className="card-head">
          <div>
            <h2>Top keywords</h2>
            <p>Observed frequencies across analyzed HTML</p>
          </div>
        </div>
        {!s.keywords.length && <Note>No keywords available.</Note>}
        {s.keywords.map((k) => (
          <div className="keyword" key={k.keyword}>
            <div className="flex justify-between items-center">
              <strong>{k.keyword}</strong>
              <span className="kw-count">{k.frequency}</span>
            </div>
            <div className="track">
              <div style={{ width: (100 * k.frequency) / top + "%" }} />
            </div>
            <small>
              {k.search_intent} ·{" "}
              {k.current_rank == null
                ? "Rank unavailable"
                : "Rank " + k.current_rank}
            </small>
          </div>
        ))}
      </section>

      {(s.technical || (s.pages && s.pages.length > 0)) && (
        <section
          className="bento-card span-12"
          aria-label="Technical checks and crawled pages"
        >
          <div className="card-head">
            <div>
              <h2>Technical &amp; page inventory</h2>
              <p>Observed HTTP status, metadata health, and indexability signals</p>
            </div>
            {s.technical && (
              <div className="checks">
                <span
                  className={
                    "badge state " + (s.technical.https_enabled ? "good" : "bad")
                  }
                >
                  HTTPS {s.technical.https_enabled ? "OK" : "Missing"}
                </span>
                <span
                  className={
                    "badge state " +
                    (s.technical.mobile_viewport_present ? "good" : "bad")
                  }
                >
                  Viewport{" "}
                  {s.technical.mobile_viewport_present ? "OK" : "Missing"}
                </span>
                <span
                  className={
                    "badge state " +
                    (s.technical.robots_txt?.allows_indexing
                      ? "good"
                      : "waiting")
                  }
                >
                  robots.txt{" "}
                  {s.technical.robots_txt?.exists
                    ? s.technical.robots_txt.allows_indexing
                      ? "Allows /"
                      : "Restricted"
                    : "None"}
                </span>
                <span
                  className={
                    "badge state " +
                    (s.technical.sitemap_xml?.exists ? "good" : "neutral")
                  }
                >
                  Sitemap{" "}
                  {s.technical.sitemap_xml?.exists
                    ? `${s.technical.sitemap_xml.url_count ?? 0} URLs`
                    : s.technical.sitemap_xml?.exists === false
                      ? "Missing"
                      : "Unchecked"}
                </span>
              </div>
            )}
          </div>
          {!!s.pages?.length && (
            <div className="page-list">
              {s.pages.map((p) => {
                const segs = Math.max(
                  1,
                  Math.min(8, Math.round((p.word_count / 600) * 8)),
                );
                return (
                  <div className="page-row" key={p.url}>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className={
                            "badge state " +
                            (p.status_code >= 200 && p.status_code < 300
                              ? "good"
                              : "bad")
                          }
                        >
                          {p.status_code}
                        </span>
                        <strong className="truncate">{p.url}</strong>
                        {p.is_homepage && <span className="pill">Root</span>}
                      </div>
                      <small className="block truncate mt-1">
                        {p.title || "Missing <title>"}
                      </small>
                    </div>
                    <div className="seg-meter" aria-hidden="true" title={`${p.word_count} words`}>
                      {Array.from({ length: 8 }, (_, idx) => (
                        <span
                          key={idx}
                          className={idx < segs ? "seg-on" : "seg-off"}
                        />
                      ))}
                    </div>
                    <div className="page-stats">
                      <span>{p.response_time_ms} ms</span>
                      <span>Title {p.title_length} ch</span>
                      <span>Desc {p.meta_description_length} ch</span>
                      <span>{p.word_count} words</span>
                      <span>{p.has_json_ld ? "JSON-LD" : "No schema"}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      <section className="bento-card span-12">
        <div className="card-head">
          <div>
            <h2>Source provenance</h2>
            <p>Module-level execution telemetry and verification status</p>
          </div>
        </div>
        {s.sources.map((src, i) => (
          <details key={i}>
            <summary>
              <span className={"dot " + src.status} />
              <span className="grow capitalize">{pretty(src.module)}</span>
              <small>
                {src.provider} · {src.origin}
              </small>
              <span className="pill">{src.status}</span>
              <ChevronDown />
            </summary>
            <p>{src.notes || "No additional source notes."}</p>
          </details>
        ))}
      </section>
    </div>
  );
}

export function Recommendations({
  sitePath,
  path,
  score,
  analyst,
  manage,
  mode,
}: {
  sitePath: string;
  path: string;
  score: Score;
  analyst: boolean;
  manage: boolean;
  mode: string;
}) {
  const cache = useQueryClient();
  const [notice, notify] = useState("");
  const [failure, fail] = useState<Error | null>(null);
  const feedback = {
    onMutate: () => {
      fail(null);
      notify("");
    },
    onError: (err: Error) => fail(err),
  };
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [model, setModel] = useState("gpt-oss");
  const compare = useMutation({
    mutationFn: (kind: "models" | "memory") =>
      api<Comparison>(path + "/intelligence", {
        kind,
        model,
        history: historyMode,
      }),
    retry: false,
  });
  const [historyMode, setHistoryMode] = useState<
    "none" | "hindsight" | "direct"
  >("hindsight");
  const plans = useQuery({
    queryKey: [sitePath, "plans"],
    queryFn: () => api<PlanActionItem[]>(sitePath + "/plans"),
  });
  const authority = useQuery({
    queryKey: [sitePath, "authority"],
    queryFn: () => api<AuthorityState>(sitePath + "/authority"),
  });
  const refresh = async () => {
    await Promise.all([
      cache.invalidateQueries({ queryKey: [sitePath, "plans"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "executions"] }),
    ]);
  };
  const createPlan = useMutation({
    mutationFn: () =>
      api(path + "/plans", {
        history: historyMode,
        ...(mode === "groq" ? { model } : {}),
      }),
    ...feedback,
    onSuccess: async () => {
      notify("Plan saved. Review the proposed changes.");
      await refresh();
    },
  });
  const decide = useMutation({
    mutationFn: (args: {
      id: string;
      decision: "approved" | "rejected";
      change_hash: string;
      reason: string;
    }) =>
      api(sitePath + "/recommendations/" + args.id + "/decisions", {
        decision: args.decision,
        change_hash: args.change_hash,
        reason: args.reason,
      }),
    ...feedback,
    onSuccess: async () => {
      notify("Decision recorded.");
      await refresh();
    },
  });
  const execute = useMutation({
    mutationFn: (approvalId: string) =>
      api(sitePath + "/approvals/" + approvalId + "/executions", {
        idempotency_key: "ui-" + approvalId.replaceAll("-", "").slice(0, 20),
      }),
    ...feedback,
    onSuccess: async () => {
      notify("Isolated execution completed.");
      await refresh();
    },
  });
  const current = (plans.data || []).filter(
    (p) => p.analysis_id === score.audit_id,
  );
  const items = current.filter((p) => p.status !== "expired");
  const expiredCount = current.length - items.length;
  const error = failure || plans.error || authority.error;
  return (
    <section>
      <div className="card sectionhead flex-wrap">
        <div>
          <h2 id="plan" tabIndex={-1}>
            Action plans &amp; approvals
          </h2>
          <p>
            Isolated test adapter ·{" "}
            {mode === "groq"
              ? "Model inference · Synthetic test history"
              : "Local rules"}{" "}
            · Canonical hash verification
          </p>
        </div>
        {analyst && (
          <div className="toolbar">
            {mode === "groq" && (
              <label className="toolbar-field">
                <span>Model</span>
                <select
                  aria-label="Model"
                  value={model}
                  disabled={compare.isPending || createPlan.isPending}
                  onChange={(e) => {
                    compare.reset();
                    setModel(e.target.value);
                  }}
                >
                  <option value="gpt-oss">GPT-OSS 120B · Groq</option>
                  <option value="nemotron">Nemotron 3 Ultra · NVIDIA</option>
                  <option value="kimi">Kimi K3.1 Pro · NVIDIA</option>
                </select>
              </label>
            )}
            <label className="toolbar-field">
              <span>Memory</span>
              <select
                disabled={compare.isPending || createPlan.isPending}
                aria-label="Memory mode"
                value={historyMode}
                onChange={(e) => {
                  compare.reset();
                  setHistoryMode(e.target.value as typeof historyMode);
                }}
              >
                <option value="hindsight">With Hindsight memory</option>
                <option value="none">Without memory</option>
                {mode === "groq" && (
                  <option value="direct">Direct site history</option>
                )}
              </select>
            </label>
            <button
              className="primary"
              disabled={
                compare.isPending ||
                createPlan.isPending ||
                !score.issues.length
              }
              onClick={() => createPlan.mutate()}
            >
              <Sparkles />
              {createPlan.isPending ? "Creating plan…" : "Create action plan"}
            </button>
          </div>
        )}
      </div>
      {analyst && mode === "groq" && (
        <>
          <div className="card mt-4">
            <h3>Read-only comparisons</h3>
            <p>
              Each comparison requests three inferences. Compare models with the
              selected history, or compare no memory, direct site history and
              Hindsight with the selected model. Only matching issue and page
              outcomes reach the model.
            </p>
            <div className="flex flex-wrap gap-2 mt-3">
              {(["models", "memory"] as const).map((kind) => (
                <button
                  key={kind}
                  className="secondary"
                  disabled={
                    compare.isPending ||
                    createPlan.isPending ||
                    !score.issues.length
                  }
                  onClick={() => compare.mutate(kind)}
                >
                  Compare {kind}
                </button>
              ))}
            </div>
            {compare.isPending && <Busy />}
            {compare.error && <Note error>{compare.error.message}</Note>}
          </div>
          {compare.data &&
            compare.data.audit_id === score.audit_id &&
            compare.data.digest === score.digest && (
              <ComparisonResults result={compare.data} />
            )}
        </>
      )}
      {!analyst && <Note>Analyst access required to generate plans.</Note>}
      {!manage && (
        <Note>
          Admin or owner role required to approve, reject, or execute actions.
        </Note>
      )}
      {manage && authority.data && !authority.data.can_execute && (
        <Note>
          Execution disabled: owner must authorize the isolated test adapter on
          the Executions tab before applying approved changes.
        </Note>
      )}
      {!score.issues.length && !items.length && (
        <Note>No findings to review.</Note>
      )}
      {error ? (
        <Note error>{error.message}</Note>
      ) : (
        notice && <Note>{notice}</Note>
      )}
      {expiredCount > 0 && (
        <p>
          <Badge state="expired" /> {expiredCount} superseded proposals hidden.
        </p>
      )}
      {createPlan.isPending && <Busy />}
      {plans.isLoading && <Busy />}
      {plans.isSuccess && !items.length && !!score.issues.length && (
        <Note>
          No active proposals for this audit. Choose a memory mode to create a
          plan.
        </Note>
      )}
      {items.map((item, index) => {
        const p = item.proposal;
        const change = p.change;
        const expired =
          !!item.approval?.expires_at &&
          Date.parse(item.approval.expires_at) <= Date.now();
        const busy =
          createPlan.isPending || decide.isPending || execute.isPending;
        return (
          <section
            id={index === 0 ? "approval" : undefined}
            tabIndex={-1}
            className="card mt-4"
            key={item.recommendation_id}
          >
            <div className="sectionhead flex-wrap">
              <div className="flex items-center gap-3 flex-wrap">
                <span className={"pill " + p.priority}>{p.priority}</span>
                <h2>{p.issue_title}</h2>
              </div>
              <div className="flex items-center gap-2">
                <Badge
                  state={
                    item.execution?.status ??
                    (expired ? "expired" : item.status)
                  }
                />
              </div>
            </div>
            <p>
              {p.affected_url} · {p.model} · {p.history} ·{" "}
              <code>{change.operation}</code>
            </p>
            <div className="diff">
              <div>
                <small>Before</small>
                <pre className="codeblock">
                  <code>{change.before_html}</code>
                </pre>
              </div>
              <div>
                <small>After preview</small>
                <pre className="codeblock">
                  <code>{change.after_html}</code>
                </pre>
              </div>
            </div>
            <p>{p.advice}</p>
            {!!p.experiments?.length && (
              <small className="block">
                {p.history === "hindsight" ? "Hindsight" : "Direct"} synthetic
                evidence ·{" "}
                {p.experiments
                  .map((ex) => `${ex.id} (${ex.origin})`)
                  .join(", ")}
              </small>
            )}
            <small className="block">
              {p.rationale} · Hash:{" "}
              <code title={item.change_hash || ""}>
                {item.change_hash?.slice(0, 16)}…
              </code>
            </small>
            {item.approval && (
              <Note>
                {item.approval.decision.toUpperCase()} on{" "}
                {date(item.approval.created_at)}
                {item.approval.reason ? ` · "${item.approval.reason}"` : ""}
              </Note>
            )}
            {manage && item.status === "proposed" && item.change_hash && (
              <div className="mt-4 flex flex-wrap gap-2 items-center">
                <input
                  className="max-w-xs"
                  aria-label="Decision note"
                  placeholder="Optional review note"
                  maxLength={500}
                  value={reasons[item.recommendation_id] || ""}
                  onChange={(e) =>
                    setReasons({
                      ...reasons,
                      [item.recommendation_id]: e.target.value,
                    })
                  }
                />
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() =>
                    decide.mutate({
                      id: item.recommendation_id,
                      decision: "approved",
                      change_hash: item.change_hash!,
                      reason: reasons[item.recommendation_id] || "",
                    })
                  }
                >
                  <Check />
                  Approve
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    decide.mutate({
                      id: item.recommendation_id,
                      decision: "rejected",
                      change_hash: item.change_hash!,
                      reason: reasons[item.recommendation_id] || "",
                    })
                  }
                >
                  <X />
                  Reject
                </button>
              </div>
            )}
            {manage &&
              item.status === "approved" &&
              item.approval &&
              !item.execution && (
                <div className="mt-4 flex flex-wrap gap-3 items-center">
                  {change.reversible ? (
                    <button
                      className="primary"
                      disabled={
                        busy ||
                        expired ||
                        !authority.data?.can_execute
                      }
                      onClick={() => execute.mutate(item.approval!.approval_id)}
                    >
                      <Play />
                      Execute (isolated test)
                    </button>
                  ) : (
                    <small>
                      Advisory finding — apply content or template updates manually; isolated test execution is not applicable.
                    </small>
                  )}
                </div>
              )}
          </section>
        );
      })}
    </section>
  );
}

export function Executions({
  sitePath,
  role,
  manage,
}: {
  sitePath: string;
  role: string;
  manage: boolean;
}) {
  const cache = useQueryClient();
  const [proof, setProof] = useState("isolated-test-sandbox");
  const [measuringId, setMeasuringId] = useState("");
  const blank = {
    rbReason: "",
    beforeScore: "",
    afterScore: "",
    beforePos: "",
    afterPos: "",
    evidence: "",
    source: "isolated-test-measurement",
  };
  const [drafts, setDrafts] = useState<Record<string, typeof blank>>({});
  const [notice, notify] = useState("");
  const [failure, fail] = useState<Error | null>(null);
  const feedback = {
    onMutate: () => {
      fail(null);
      notify("");
    },
    onError: (err: Error) => fail(err),
  };
  const authority = useQuery({
    queryKey: [sitePath, "authority"],
    queryFn: () => api<AuthorityState>(sitePath + "/authority"),
  });
  const history = useQuery({
    queryKey: [sitePath, "executions"],
    queryFn: () => api<ExecutionHistory>(sitePath + "/executions"),
  });
  const outcomes = useQuery({
    queryKey: [sitePath, "outcomes"],
    queryFn: () => api<OutcomeRecord[]>(sitePath + "/outcomes"),
  });
  const refresh = async () => {
    await Promise.all([
      cache.invalidateQueries({ queryKey: [sitePath, "authority"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "executions"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "plans"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "outcomes"] }),
    ]);
  };
  const setAuth = useMutation({
    mutationFn: (status: "authorized" | "revoked") =>
      api<AuthorityState>(sitePath + "/authority", {
        status,
        proof_ref: status === "authorized" ? proof : null,
        ttl_hours: 24,
      }),
    ...feedback,
    onSuccess: async () => {
      notify("Execution authority updated.");
      await refresh();
    },
  });
  const rollback = useMutation({
    mutationFn: (executionId: string) =>
      api(sitePath + "/executions/" + executionId + "/rollback", {
        reason: drafts[executionId]?.rbReason || "",
      }),
    ...feedback,
    onSuccess: async () => {
      notify("Isolated execution rolled back.");
      await refresh();
    },
  });
  const recordOutcome = useMutation({
    ...feedback,
    mutationFn: (executionId: string) => {
      const { beforeScore, afterScore, beforePos, afterPos, evidence, source } =
        drafts[executionId] || blank;
      const num = (v: string) => {
        if (!v.trim()) return null;
        if (!Number.isFinite(Number(v)))
          throw Error("Enter a finite number or leave the metric blank.");
        return Number(v);
      };
      const metrics_before: OutcomeMetrics = {
        seo_score: num(beforeScore),
        average_search_position: num(beforePos),
      };
      const metrics_after: OutcomeMetrics = {
        seo_score: num(afterScore),
        average_search_position: num(afterPos),
      };
      return api(sitePath + "/executions/" + executionId + "/outcomes", {
        metrics_before,
        metrics_after,
        evidence,
        source,
      });
    },
    onSuccess: async (_, id) => {
      setMeasuringId((current) => (current === id ? "" : current));
      setDrafts((old) => ({ ...old, [id]: blank }));
      notify("Synthetic outcome saved. Sync it to Hindsight when ready.");
      await refresh();
    },
  });
  const syncOutbox = useMutation({
    mutationFn: () =>
      api<{ processed: number; outcomes: OutcomeRecord[] }>(
        sitePath + "/outcomes/sync",
        {},
      ),
    ...feedback,
    onSuccess: async ({ processed, outcomes }) => {
      const sent = outcomes.filter((o) => o.outbox?.status === "sent").length;
      notify(
        processed
          ? "Hindsight delivery: " +
              sent +
              " of " +
              processed +
              " sent. Check each outcome below."
          : "No outcomes due for sync. Check pending retry times.",
      );
      await refresh();
    },
  });
  const owner = role === "owner";
  const error = authority.error || history.error || outcomes.error || failure;
  if (authority.isLoading || history.isLoading || outcomes.isLoading)
    return <Busy />;
  return (
    <>
      {error ? (
        <Note error>{error.message}</Note>
      ) : (
        notice && <Note>{notice}</Note>
      )}
      <section className="card">
        <div className="sectionhead flex-wrap">
          <div>
            <h2 id="execution" tabIndex={-1}>
              <ShieldCheck />
              Ownership &amp; execution authority
            </h2>
            <p>
              Isolated test adapter only — never modifies live websites. Status:{" "}
              <Badge state={authority.data?.status || "unavailable"} />
              {authority.data?.expires_at
                ? ` · Expires ${date(authority.data.expires_at)}`
                : ""}
            </p>
          </div>
          <Badge
            state={authority.data?.can_execute ? "authorized" : "blocked"}
          />
        </div>
        {authority.data?.proof_ref && (
          <p>
            Proof ref: <code>{authority.data.proof_ref}</code>
          </p>
        )}
        {owner ? (
          <div className="mt-4 flex flex-wrap gap-2 items-center">
            <input
              className="max-w-xs"
              aria-label="Ownership or test sandbox proof"
              value={proof}
              onChange={(e) => setProof(e.target.value)}
              maxLength={200}
            />
            <button
              className="primary"
              disabled={setAuth.isPending || !proof.trim()}
              onClick={() => setAuth.mutate("authorized")}
            >
              Authorize isolated test
            </button>
            {authority.data?.status === "authorized" && (
              <button
                className="secondary"
                disabled={setAuth.isPending}
                onClick={() => setAuth.mutate("revoked")}
              >
                Revoke authority
              </button>
            )}
          </div>
        ) : (
          <Note>
            Only the workspace owner can authorize or revoke site execution.
          </Note>
        )}
      </section>

      <div className="columns mt-5">
        <section className="card">
          <h2 id="outcome" tabIndex={-1}>
            Execution history
          </h2>
          <p>
            Record synthetic outcomes on applied tests below. No live website is
            changed.
          </p>
          <p>Controlled isolated-test changes with idempotency and rollback</p>
          {!history.data?.executions.length && (
            <Note>No executions recorded for this website yet.</Note>
          )}
          {history.data?.executions.map((e, index) => {
            const draft = drafts[e.execution_id] || blank;
            const update = (key: keyof typeof blank, value: string) =>
              setDrafts((all) => ({
                ...all,
                [e.execution_id]: {
                  ...(all[e.execution_id] || blank),
                  [key]: value,
                },
              }));
            return (
              <AnimatedListItem index={index} key={e.execution_id}>
                <div className="sectionhead">
                  <strong>
                    Isolated test · <Badge state={e.status} />
                  </strong>
                  <small>{date(e.created_at)}</small>
                </div>
                <small>
                  Key: <code>{e.idempotency_key}</code> · Hash:{" "}
                  <code>{e.change_hash.slice(0, 16)}…</code>
                </small>
                <div className="diff">
                  <div>
                    <small>Before state</small>
                    <pre className="codeblock">
                      <code>{JSON.stringify(e.before_state, null, 2)}</code>
                    </pre>
                  </div>
                  <div>
                    <small>After state</small>
                    <pre className="codeblock">
                      <code>{JSON.stringify(e.after_state, null, 2)}</code>
                    </pre>
                  </div>
                </div>
                {e.rolled_back_at && (
                  <small>Rolled back on {date(e.rolled_back_at)}</small>
                )}
                {manage &&
                  !outcomes.data?.some(
                    (o) => o.execution_id === e.execution_id,
                  ) && (
                    <div className="mt-2">
                      <button
                        className="secondary"
                        onClick={() =>
                          setMeasuringId(
                            measuringId === e.execution_id
                              ? ""
                              : e.execution_id,
                          )
                        }
                      >
                        Record isolated test outcome
                      </button>
                      {measuringId === e.execution_id && (
                        <div className="mt-3 grid gap-2">
                          <small>
                            Isolated test observation only (synthetic
                            provenance; leave blank if unavailable).
                          </small>
                          <div className="diff">
                            <input
                              aria-label="Before SEO score"
                              placeholder="Before SEO score (0-100)"
                              value={draft.beforeScore}
                              onChange={(ev) =>
                                update("beforeScore", ev.target.value)
                              }
                            />
                            <input
                              aria-label="After SEO score"
                              placeholder="After SEO score (0-100)"
                              value={draft.afterScore}
                              onChange={(ev) =>
                                update("afterScore", ev.target.value)
                              }
                            />
                            <input
                              aria-label="Before search position"
                              placeholder="Before avg position (>=1)"
                              value={draft.beforePos}
                              onChange={(ev) =>
                                update("beforePos", ev.target.value)
                              }
                            />
                            <input
                              aria-label="After search position"
                              placeholder="After avg position (>=1)"
                              value={draft.afterPos}
                              onChange={(ev) =>
                                update("afterPos", ev.target.value)
                              }
                            />
                          </div>
                          <input
                            aria-label="Measurement source"
                            placeholder="Source"
                            value={draft.source}
                            onChange={(ev) => update("source", ev.target.value)}
                          />
                          <input
                            aria-label="Outcome evidence"
                            placeholder="Observed evidence note"
                            value={draft.evidence}
                            onChange={(ev) =>
                              update("evidence", ev.target.value)
                            }
                          />
                          <button
                            className="primary"
                            disabled={
                              recordOutcome.isPending || !draft.evidence.trim()
                            }
                            onClick={() => recordOutcome.mutate(e.execution_id)}
                          >
                            Save &amp; queue for Hindsight
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                {manage && e.status === "applied" && (
                  <div className="mt-2 flex flex-wrap gap-2 items-center">
                    <input
                      className="max-w-xs"
                      aria-label="Rollback reason"
                      placeholder="Rollback reason (optional)"
                      maxLength={300}
                      value={draft.rbReason}
                      onChange={(r) => update("rbReason", r.target.value)}
                    />
                    <button
                      className="secondary"
                      disabled={
                        rollback.isPending || !authority.data?.can_execute
                      }
                      onClick={() => rollback.mutate(e.execution_id)}
                    >
                      <RotateCcw />
                      Rollback
                    </button>
                  </div>
                )}
              </AnimatedListItem>
            );
          })}
        </section>

        <section className="card">
          <h2>
            <History />
            Immutable audit trail
          </h2>
          <p>Approvals, rejections, authority and execution events</p>
          {!history.data?.audit_trail.length && (
            <Note>No audit events recorded.</Note>
          )}
          {history.data?.audit_trail.map((ev) => (
            <div className="event" key={ev.id}>
              <small>{date(ev.created_at)}</small>
              <strong>{ev.event}</strong>
              <small>
                Actor <code>{ev.actor_id.slice(0, 8)}</code> · Resource{" "}
                <code>{ev.resource_id.slice(0, 8)}</code>
              </small>
            </div>
          ))}
        </section>
      </div>

      <section className="card mt-5">
        <div className="sectionhead flex-wrap">
          <div>
            <h2>
              <Database />
              Outcomes &amp; Hindsight feedback loop
            </h2>
            <p>
              Before/after isolated test observations, classification, and
              outbox sync status
            </p>
          </div>
          {manage && (
            <button
              className="primary"
              disabled={syncOutbox.isPending}
              onClick={() => syncOutbox.mutate()}
            >
              {syncOutbox.isPending ? "Syncing…" : "Sync to Hindsight"}
            </button>
          )}
        </div>
        {!outcomes.data?.length && (
          <Note>No experiment outcomes recorded yet.</Note>
        )}
        {outcomes.data?.map((o) => (
          <div className="event" key={o.outcome_id}>
            <div className="sectionhead flex-wrap">
              <strong>
                <Badge state={o.classification} /> ({o.hindsight_outcome}) ·{" "}
                {o.data_mode}
              </strong>
              <span>
                Hindsight delivery ·{" "}
                <Badge state={o.outbox?.status || "unknown"} /> (attempts{" "}
                {o.outbox?.attempts ?? 0})
              </span>
            </div>
            <small>
              Implemented {date(o.implemented_at)} · Evaluated{" "}
              {date(o.evaluated_at)} · Source: {o.source}
            </small>
            <p>{o.evidence}</p>
            <div className="diff">
              <div>
                <small>Before metrics</small>
                <pre className="codeblock">
                  <code>{JSON.stringify(o.metrics_before, null, 2)}</code>
                </pre>
              </div>
              <div>
                <small>After metrics</small>
                <pre className="codeblock">
                  <code>{JSON.stringify(o.metrics_after, null, 2)}</code>
                </pre>
              </div>
            </div>
            {o.outbox?.error_code && (
              <small>Last sync error: {o.outbox.error_code}</small>
            )}
            {o.outbox?.receipt?.bank_id && (
              <small>
                Retained to test bank <code>{o.outbox.receipt.bank_id}</code> ·
                Doc <code>{o.document_id.slice(0, 16)}…</code>
              </small>
            )}
          </div>
        ))}
      </section>
    </>
  );
}

export function Timeline({
  path,
  items,
  select,
}: {
  path: string;
  items: HistoryItem[];
  select: (id: string) => void;
}) {
  const recall = useQuery({
    queryKey: [path, "recall"],
    queryFn: () => api<Memory[]>(path + "/memories"),
    enabled: false,
  });
  return (
      <div className="bento-grid">
        <section className="bento-card span-12">
          <div className="card-head">
            <div>
              <h2>Audit score trend</h2>
              <p>Observed scores across recorded test snapshots</p>
            </div>
          </div>
          <ScoreTrendChart items={items} />
        </section>
        <section className="bento-card span-7">
          <h2 id="memory" tabIndex={-1}>
            <Database />
            Hindsight recall
          </h2>
          <p>
            Relevant observations from this website’s test bank, ordered by date.
            Recall may return only a subset.
          </p>
          <button
            className="secondary-pill my-4"
            onClick={() => recall.refetch()}
            disabled={recall.isFetching}
          >
            {recall.isFetching ? "Recalling…" : "Recall memories"}
          </button>
          {recall.isFetching && <Busy />}
          {recall.error ? (
            <Note error>{recall.error.message}</Note>
          ) : recall.data?.length === 0 ? (
            <Note>No matching memories with verified source metadata.</Note>
          ) : (
            <AnimatedList>
              {recall.data?.map((m, i) => (
                <AnimatedListItem
                  index={i}
                  key={[m.reference, m.date, m.text, i].join("|")}
                >
                  <small>
                    {date(m.date)} · {m.mode}
                  </small>
                  <h3>
                    {pretty(m.kind)} · {m.reference}
                  </h3>
                  <p>{m.text}</p>
                </AnimatedListItem>
              ))}
            </AnimatedList>
          )}
        </section>
        <section className="bento-card span-5">
          <h2>
            <History />
            Audit history
          </h2>
          <p>
            Snapshot queue only. Outcome delivery is tracked under Workflow.
          </p>
          {!items.length && <Note>No audits recorded.</Note>}
          {items.map((i) => (
            <button className="event" key={i.id} onClick={() => select(i.id)}>
              <small>{date(i.observed_at)}</small>
              <strong>
                Score {i.score} · {i.mode}
              </strong>
              <small>
                Audit queue · <Badge state={i.sync_status || "unavailable"} />
              </small>
            </button>
          ))}
        </section>
      </div>
  );
}

export function Lab() {
  const runs = useQuery({
    queryKey: ["recordings"],
    queryFn: () => api<Run[]>("/preview/learning"),
  });
  const [index, set] = useState(0);
  if (runs.isLoading) return <Busy />;
  const run = runs.data?.[index];
  if (!run)
    return (
      <Note error>
        Recording unavailable.{" "}
        <button onClick={() => runs.refetch()}>Retry</button>
      </Note>
    );
  const labels = {
    none: "No memory",
    direct: "Direct history",
    hindsight: "Hindsight",
  };
  const actions = {
    test: "Controlled test",
    avoid: "Avoid tactic",
    gather: "Gather evidence",
  };
  return (
    <>
      <div className="heading">
        <div>
          <h1>Comparison lab</h1>
          <p>Recorded replay · Synthetic experiments · {run.audit.page}</p>
        </div>
        <select
          aria-label="Recording"
          value={index}
          onChange={(e) => set(Number(e.target.value))}
        >
          <option value={0}>Repeat run</option>
          <option value={1}>Initial run</option>
        </select>
      </div>
      <Note>
        {run.model} · {date(run.recorded)} · Same inputs except history. Compare
        each decision and its evidence. Synthetic outcomes cannot establish real
        SEO impact.
      </Note>
      {run.cases.map((c, i) => {
        const votes = run.arms.map((a) => a.decisions?.[i]?.action);
        return (
          <section className="card mt-4" key={c.issue}>
            <div className="sectionhead flex-wrap">
              <h2>{c.proposal}</h2>
              <span className="badge">
                {votes.includes(undefined)
                  ? "Incomplete"
                  : new Set(votes).size === 1
                    ? "Tie"
                    : "Different decisions"}
              </span>
            </div>
            <div className="trio">
              {run.arms.map((arm) => {
                const d = arm.decisions?.[i];
                return (
                  <SpotlightCard key={arm.arm}>
                    <small>{labels[arm.arm]}</small>
                    {d ? (
                      <>
                        <h3>{actions[d.action]}</h3>
                        <p>{run.reasons[d.reason]}</p>
                        {d.experiment !== "none" && (
                          <small>
                            Synthetic trial {d.experiment} ·{" "}
                            {run.synthetic_history[d.experiment].evidence}
                          </small>
                        )}
                      </>
                    ) : (
                      <p>Rejected · {pretty(arm.error || "unavailable")}</p>
                    )}
                  </SpotlightCard>
                );
              })}
            </div>
          </section>
        );
      })}
    </>
  );
}
