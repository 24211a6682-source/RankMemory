import { Note } from "./status";
import { SpotlightCard } from "./effects";

export type Arm = {
  model: string;
  provider: string;
  history: string;
  elapsed_ms?: number;
  available?: number;
  error?: string;
  actions?: {
    issue: string;
    page: string;
    choice: string;
    advice: string;
    rationale: string;
    references: string[];
  }[];
};
export type Comparison = {
  audit_id: string;
  digest: string;
  kind: "models" | "memory";
  arms: Arm[];
};
export function ComparisonResults({ result }: { result: Comparison }) {
  const valid = result.arms.filter((a) => !a.error && a.actions);
  const complete = valid.length === 3;
  const differences = valid[0]?.actions?.filter((action, i) =>
    valid.some((a) => a.actions?.[i]?.choice !== action.choice),
  ).length;
  const finalDifferences = valid[0]?.actions?.filter((action, i) =>
    valid.some((a) => a.actions?.[i]?.advice !== action.advice),
  ).length;
  const evidenceOnly = valid[0]?.actions?.filter(
    (action, i) =>
      valid.every(
        (a) =>
          a.actions?.[i]?.advice === action.advice &&
          a.actions?.[i]?.choice === action.choice,
      ) &&
      valid.some(
        (a) =>
          JSON.stringify(a.actions?.[i]?.references) !==
          JSON.stringify(action.references),
      ),
  ).length;
  return (
    <section className="card mt-4" aria-label="Comparison results">
      <h2>
        {result.kind === "models" ? "Model comparison" : "Memory comparison"}
      </h2>
      <p>
        Read-only · Synthetic test outcomes · Audit {result.digest.slice(0, 12)}{" "}
        · No proposals saved
      </p>
      {complete ? (
        <Note>
          {differences} findings with different model choices ·{" "}
          {finalDifferences} with different final recommendations after safety
          checks · {evidenceOnly} with evidence changes only.
        </Note>
      ) : (
        <Note error>
          Incomplete comparison · {valid.length} of 3 validated. Failed arms
          cannot be counted as ties.
        </Note>
      )}
      <div className="trio">
        {result.arms.map((a) => (
          <SpotlightCard key={a.model + a.history}>
            <h3>{a.model}</h3>
            <p>
              {a.provider} · {a.history}
            </p>
            {a.error ? (
              <Note error>{a.error.replaceAll("_", " ")}</Note>
            ) : (
              <>
                <small>
                  {a.elapsed_ms} ms · {a.available} history records available
                </small>
                {a.history !== "none" && !a.available && (
                  <Note>No verified outcomes available for this arm.</Note>
                )}
                {a.actions?.map((item, i) => (
                  <div className="event" key={i}>
                    <strong>
                      {i + 1}. {item.issue}
                    </strong>
                    <small className="block">{item.page}</small>
                    <p>{item.advice}</p>
                    <small>{item.rationale}</small>
                    <small className="block">
                      {item.references.length
                        ? "Synthetic evidence · " + item.references.join(", ")
                        : "Audit evidence only"}
                    </small>
                  </div>
                ))}
              </>
            )}
          </SpotlightCard>
        ))}
      </div>
    </section>
  );
}
