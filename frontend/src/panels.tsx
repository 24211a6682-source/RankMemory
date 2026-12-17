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
} from "lucide-react";
import {
  api,
  date,
  type AuthorityState,
  type ExecutionHistory,
  type PlanActionItem,
  type Score,
  type HistoryItem,
  type Memory,
  type Run,
} from "./api";
import { Note, Busy } from "./status";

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
  return (
    <>
      <div className="metrics">
        <div className="card ringcard">
          <svg
            viewBox="0 0 100 100"
            role="img"
            aria-label={"SEO score " + s.seo_score}
          >
            <circle cx="50" cy="50" r="42" stroke="#2b3544" />
            <circle
              cx="50"
              cy="50"
              r="42"
              pathLength="100"
              strokeDasharray={s.seo_score + " 100"}
              stroke="var(--mint)"
              strokeLinecap="round"
              transform="rotate(-90 50 50)"
            />
            <text x="50" y="59" textAnchor="middle">
              {s.seo_score}
            </text>
          </svg>
          <div>
            <h3>SEO score</h3>
            <p>Out of 100</p>
            <small>{s.methodology}</small>
          </div>
        </div>
        {[
          [
            FileText,
            "Pages analyzed",
            s.pages_crawled,
            s.metrics.total_word_count.toLocaleString() + " words",
          ],
          [
            TriangleAlert,
            "Issues found",
            s.issues.length,
            s.issues.filter((i) => i.severity === "high").length +
              " high priority",
          ],
          [
            Quote,
            "AI citation rate",
            rate == null ? "—" : (100 * rate).toFixed(1) + "%",
            rate == null
              ? "Unavailable"
              : s.citations.queries_tested_count + " queries",
          ],
        ].map(([Icon, label, v, n]) => {
          const I = Icon as typeof FileText;
          return (
            <div className="card stat" key={String(label)}>
              <h3>
                <I />
                {String(label)}
              </h3>
              <strong>{String(v)}</strong>
              <p>{String(n)}</p>
            </div>
          );
        })}
      </div>
      {s.warnings.map((w) => (
        <Note key={w}>{w}</Note>
      ))}
      <div className="columns">
        <section className="card">
          <div className="sectionhead">
            <h2>Audit findings</h2>
            <select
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
          {!issues.length && <p>No matching issues.</p>}
          {issues.map((i) => (
            <details key={i.issue_id + i.affected_url}>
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
          ))}
          <button className="link mt-4" onClick={next}>
            Review recommendations <ArrowUpRight />
          </button>
        </section>
        <section className="card">
          <h2>Top keywords</h2>
          <p>Occurrences across analyzed pages</p>
          {!s.keywords.length && <Note>No keywords available.</Note>}
          {s.keywords.map((k) => (
            <div className="keyword" key={k.keyword}>
              <div className="flex justify-between">
                <strong>{k.keyword}</strong>
                <span>{k.frequency}</span>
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
      </div>
      <section className="card mt-5">
        <h2>Source provenance</h2>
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
    </>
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
  const [reasons, setReasons] = useState<Record<string, string>>({});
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
    mutationFn: () => api(path + "/plans", { history: "none" }),
    onSuccess: refresh,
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
    onSuccess: refresh,
  });
  const execute = useMutation({
    mutationFn: (approvalId: string) =>
      api(sitePath + "/approvals/" + approvalId + "/executions", {
        idempotency_key: "ui-" + approvalId.replaceAll("-", "").slice(0, 20),
      }),
    onSuccess: refresh,
  });
  const current = (plans.data || []).filter(
    (p) => p.analysis_id === score.audit_id && p.status !== "expired",
  );
  const items = current.length
    ? current
    : (plans.data || []).filter((p) => p.status !== "expired");
  const error =
    createPlan.error || decide.error || execute.error || plans.error;
  return (
    <section>
      <div className="card sectionhead flex-wrap">
        <div>
          <h2>Action plans &amp; approvals</h2>
          <p>
            Isolated test adapter · {mode === "groq" ? "Groq" : "Local rules"} ·
            Canonical hash verification
          </p>
        </div>
        {analyst && (
          <button
            className="primary"
            disabled={createPlan.isPending || !score.issues.length}
            onClick={() => createPlan.mutate()}
          >
            <Sparkles />
            {createPlan.isPending ? "Creating plan…" : "Create action plan"}
          </button>
        )}
      </div>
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
      {error && <Note error>{error.message}</Note>}
      {plans.isLoading && <Busy />}
      {items.map((item) => {
        const p = item.proposal;
        const change = p.change;
        const busy = decide.isPending || execute.isPending;
        return (
          <section className="card mt-4" key={item.recommendation_id}>
            <div className="sectionhead flex-wrap">
              <div className="flex items-center gap-3 flex-wrap">
                <span className={"pill " + p.priority}>{p.priority}</span>
                <h2>{p.issue_title}</h2>
              </div>
              <div className="flex items-center gap-2">
                <span className="badge">
                  {item.execution ? item.execution.status : item.status}
                </span>
              </div>
            </div>
            <p>
              {p.affected_url} · {p.model} ·{" "}
              <code>{change.operation}</code>
            </p>
            <div className="diff">
              <div>
                <small>Before</small>
                <p>
                  <code>{change.before_html}</code>
                </p>
              </div>
              <div>
                <small>After preview</small>
                <p>
                  <code>{change.after_html}</code>
                </p>
              </div>
            </div>
            <p>{p.advice}</p>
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
                  <button
                    className="primary"
                    disabled={
                      busy || !change.reversible || !authority.data?.can_execute
                    }
                    onClick={() => execute.mutate(item.approval!.approval_id)}
                  >
                    <Play />
                    {change.reversible
                      ? "Execute (isolated test)"
                      : "Advisory only"}
                  </button>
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
  const [rbReason, setRbReason] = useState("");
  const authority = useQuery({
    queryKey: [sitePath, "authority"],
    queryFn: () => api<AuthorityState>(sitePath + "/authority"),
  });
  const history = useQuery({
    queryKey: [sitePath, "executions"],
    queryFn: () => api<ExecutionHistory>(sitePath + "/executions"),
  });
  const refresh = async () => {
    await Promise.all([
      cache.invalidateQueries({ queryKey: [sitePath, "authority"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "executions"] }),
      cache.invalidateQueries({ queryKey: [sitePath, "plans"] }),
    ]);
  };
  const setAuth = useMutation({
    mutationFn: (status: "authorized" | "revoked") =>
      api<AuthorityState>(sitePath + "/authority", {
        status,
        proof_ref: status === "authorized" ? proof : null,
        ttl_hours: 24,
      }),
    onSuccess: refresh,
  });
  const rollback = useMutation({
    mutationFn: (executionId: string) =>
      api(sitePath + "/executions/" + executionId + "/rollback", {
        reason: rbReason,
      }),
    onSuccess: refresh,
  });
  const owner = role === "owner";
  const error =
    authority.error || history.error || setAuth.error || rollback.error;
  if (authority.isLoading || history.isLoading) return <Busy />;
  return (
    <>
      {error && <Note error>{error.message}</Note>}
      <section className="card">
        <div className="sectionhead flex-wrap">
          <div>
            <h2>
              <ShieldCheck />
              Ownership &amp; execution authority
            </h2>
            <p>
              Isolated test adapter only — never modifies live websites.
              Status:{" "}
              <strong>{authority.data?.status || "public"}</strong>
              {authority.data?.expires_at
                ? ` · Expires ${date(authority.data.expires_at)}`
                : ""}
            </p>
          </div>
          <span className="badge">
            {authority.data?.can_execute ? "Execution enabled" : "Blocked"}
          </span>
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
          <Note>Only the workspace owner can authorize or revoke site execution.</Note>
        )}
      </section>

      <div className="columns mt-5">
        <section className="card">
          <h2>Execution history</h2>
          <p>Controlled isolated-test changes with idempotency and rollback</p>
          {!history.data?.executions.length && (
            <Note>No executions recorded for this website yet.</Note>
          )}
          {history.data?.executions.map((e) => (
            <div className="event" key={e.execution_id}>
              <div className="sectionhead">
                <strong>
                  {e.connector} · {e.status}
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
                  <p>
                    <code>{JSON.stringify(e.before_state)}</code>
                  </p>
                </div>
                <div>
                  <small>After state</small>
                  <p>
                    <code>{JSON.stringify(e.after_state)}</code>
                  </p>
                </div>
              </div>
              {e.rolled_back_at && (
                <small>Rolled back on {date(e.rolled_back_at)}</small>
              )}
              {manage && e.status === "applied" && (
                <div className="mt-2 flex flex-wrap gap-2 items-center">
                  <input
                    className="max-w-xs"
                    aria-label="Rollback reason"
                    placeholder="Rollback reason (optional)"
                    maxLength={300}
                    value={rbReason}
                    onChange={(r) => setRbReason(r.target.value)}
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
            </div>
          ))}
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
    <div className="columns">
      <section className="card">
        <h2>
          <Database />
          Hindsight recall
        </h2>
        <p>
          Relevant observations from this website’s test bank, ordered by date.
          Recall may return only a subset.
        </p>
        <button
          className="secondary my-4"
          onClick={() => recall.refetch()}
          disabled={recall.isFetching}
        >
          {recall.isFetching ? "Recalling…" : "Recall memories"}
        </button>
        {recall.error ? (
          <Note error>{recall.error.message}</Note>
        ) : recall.data?.length === 0 ? (
          <Note>No matching memories with verified source metadata.</Note>
        ) : (
          recall.data?.map((m, i) => (
            <div className="event" key={i}>
              <small>
                {date(m.date)} · {m.mode}
              </small>
              <h3>
                {pretty(m.kind)} · {m.reference}
              </h3>
              <p>{m.text}</p>
            </div>
          ))
        )}
      </section>
      <section className="card">
        <h2>
          <History />
          Audit history
        </h2>
        <p>Stored snapshots and memory delivery status</p>
        {!items.length && <Note>No audits recorded.</Note>}
        {items.map((i) => (
          <button className="event" key={i.id} onClick={() => select(i.id)}>
            <small>{date(i.observed_at)}</small>
            <strong>
              Score {i.score} · {i.mode}
            </strong>
            <small>Outbox · {i.sync_status || "unavailable"}</small>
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
          <p>Phase 6 recording · Synthetic experiments · {run.audit.page}</p>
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
        {run.model} · {date(run.recorded)} · Same inputs except history.
        Decisions are recorded observations, not proof of improvement.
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
                  <div key={arm.arm}>
                    <small>{labels[arm.arm]}</small>
                    {d ? (
                      <>
                        <h3>{actions[d.action]}</h3>
                        <p>{run.reasons[d.reason]}</p>
                        {d.experiment !== "none" && (
                          <small>
                            {d.experiment} ·{" "}
                            {run.synthetic_history[d.experiment].evidence}
                          </small>
                        )}
                      </>
                    ) : (
                      <p>Rejected · {pretty(arm.error || "unavailable")}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
    </>
  );
}
