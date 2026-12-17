import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  FileText,
  TriangleAlert,
  Quote,
  ChevronDown,
  Database,
  Sparkles,
  History,
} from "lucide-react";
import {
  api,
  date,
  type Score,
  type HistoryItem,
  type Memory,
  type Plan,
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
  path,
  score,
  analyst,
  mode,
}: {
  path: string;
  score: Score;
  analyst: boolean;
  mode: string;
}) {
  const plan = useMutation({
    mutationFn: async () => {
      const p = await api<Plan>(path + "/recommendations", { history: "none" });
      if (
        p.audit_id !== score.audit_id ||
        p.digest !== score.digest ||
        p.actions.some(
          (a) =>
            !score.issues.some(
              (i) =>
                i.issue_id === a.finding.id &&
                i.affected_url === a.finding.page,
            ),
        )
      )
        throw Error("Snapshot or evidence mismatch.");
      return p;
    },
  });
  return (
    <section>
      <div className="card sectionhead flex-wrap">
        <div>
          <h2>Recommendation preview</h2>
          <p>
            Read only · {mode === "groq" ? "Groq" : "Local rules"} · Audit
            evidence only
          </p>
        </div>
        {analyst && (
          <button
            className="primary"
            disabled={plan.isPending || !score.issues.length}
            onClick={() => plan.mutate()}
          >
            <Sparkles />
            {plan.isPending ? "Generating…" : "Generate recommendations"}
          </button>
        )}
      </div>
      {!analyst && <Note>Analyst access required.</Note>}
      {!score.issues.length && <Note>No findings to review.</Note>}
      {plan.error && <Note error>{plan.error.message}</Note>}
      {plan.data?.actions.map((a) => {
        const issue = score.issues.find(
          (i) =>
            i.issue_id === a.finding.id && i.affected_url === a.finding.page,
        )!;
        return (
          <section className="card mt-4" key={a.action_id}>
            <div className="flex items-center gap-3">
              <span className={"pill " + a.priority}>{a.priority}</span>
              <h2>{issue.title}</h2>
            </div>
            <p>
              {a.finding.page} · {plan.data.model}
            </p>
            <div className="diff">
              <div>
                <small>Observed</small>
                <p>{issue.evidence}</p>
              </div>
              <div>
                <small>Proposed action</small>
                <p>{a.advice}</p>
              </div>
            </div>
            <small>{a.rationale}</small>
          </section>
        );
      })}
    </section>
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
