import { useState, useEffect } from "react";
import type { ReactNode } from "react";
import { LoaderCircle } from "lucide-react";
export function Note({
  children,
  error = false,
}: {
  children: ReactNode;
  error?: boolean;
}) {
  return (
    <div
      className={"note " + (error ? "error" : "")}
      role={error ? "alert" : "status"}
    >
      {children}
    </div>
  );
}
export function Busy() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(timer);
  }, []);
  return (
    <Note>
      <LoaderCircle className="animate-spin inline mr-2" />
      {slow
        ? "Still waiting. Render may be waking up. Keep this page open."
        : "Loading…"}
    </Note>
  );
}

export function Badge({ state }: { state: string }) {
  const tone = [
    "approved",
    "authorized",
    "sent",
    "improved",
    "applied",
  ].includes(state)
    ? "good"
    : ["blocked", "rejected", "revoked", "failed", "dead", "degraded"].includes(
          state,
        )
      ? "bad"
      : ["pending", "retry", "leased", "proposed"].includes(state)
        ? "waiting"
        : "neutral";
  return (
    <span className={"badge state " + tone}>{state.replaceAll("_", " ")}</span>
  );
}
