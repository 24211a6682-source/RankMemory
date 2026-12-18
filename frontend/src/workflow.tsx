import { useQuery } from "@tanstack/react-query";
import {
  api,
  type PlanActionItem,
  type OutcomeRecord,
  type Memory,
} from "./api";
import { Note } from "./status";

// A read-only React Bits Stepper adaptation. Navigation never completes a step.
export function Workflow({
  path,
  id,
  go,
  tab,
}: {
  path: string;
  id?: string;
  go: (tab: number) => void;
  tab: number;
}) {
  const plans = useQuery({
    queryKey: [path, "plans"],
    queryFn: () => api<PlanActionItem[]>(path + "/plans"),
    enabled: !!id,
  });
  const items =
    plans.data?.filter((p) => p.analysis_id === id && p.status !== "expired") ??
    [];
  const executions = items.flatMap((p) => (p.execution ? [p.execution] : []));
  const outcomes = useQuery({
    queryKey: [path, "outcomes"],
    queryFn: () => api<OutcomeRecord[]>(path + "/outcomes"),
    enabled: executions.length > 0,
  });
  const records =
    outcomes.data?.filter((o) =>
      executions.some((e) => e.execution_id === o.execution_id),
    ) ?? [];
  const recall = useQuery<Memory[]>({
    queryKey: [path, "recall"],
    enabled: false,
    queryFn: () => api<Memory[]>(path + "/memories"),
  });
  const recalled =
    !recall.error &&
    records.some((o) =>
      recall.data?.some(
        (m) =>
          m.kind === "optimization_outcome" && m.reference === o.experiment_id,
      ),
    );
  const stages = [
    ["Audit", 0, !!id],
    ["Plan", 1, items.length > 0],
    ["Approval", 1, items.some((p) => p.approval?.decision === "approved")],
    [
      "Execution",
      2,
      executions.some(
        (e) => e.status === "applied" || e.status === "rolled_back",
      ),
    ],
    ["Outcome", 2, records.length > 0],
    ["Memory", 3, recalled],
  ] as const;
  const pending = stages.findIndex((s) => !s[2]);
  return (
    <nav className="workflow" aria-label="Audit progress">
      <small>Isolated test · Recorded milestones for this audit</small>
      <ol>
        {stages.map(([title, target, done], i) => (
          <li key={title}>
            <button
              type="button"
              aria-current={pending === i ? "step" : undefined}
              aria-label={`${title} milestone${done ? " (recorded)" : ""}`}
              className={done ? "recorded" : ""}
              onClick={() => {
                go(target);
                const destination = [
                  "audit",
                  "plan",
                  "approval",
                  "execution",
                  "outcome",
                  "memory",
                ][i];
                requestAnimationFrame(() => {
                  const el =
                    document.getElementById(destination) ??
                    document.getElementById("panel");
                  el?.focus({ preventScroll: true });
                  el?.scrollIntoView({ block: "start" });
                });
              }}
            >
              <span aria-hidden="true">{done ? "✓" : i + 1}</span>
              {title}
              <span className="sr-only">
                {done ? " recorded" : " unconfirmed"}
              </span>
            </button>
          </li>
        ))}
      </ol>
      {plans.error || outcomes.error ? (
        <Note error>Some milestones are unavailable.</Note>
      ) : plans.isFetching || outcomes.isFetching ? (
        <small>Checking progress…</small>
      ) : (
        <small>
          {tab === 1
            ? "Review the diff before approving. Execution requires owner authorization."
            : tab === 2
              ? "Record synthetic observations here. Sync before recalling memory."
              : tab === 3
                ? "Recall to confirm a matching experiment. Sent indicates delivery only."
                : pending < 0
                  ? "Recall verified. Revisit Plan to compare advice."
                  : "Choose a step to inspect its evidence."}
        </small>
      )}
    </nav>
  );
}
