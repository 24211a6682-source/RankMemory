import { useState } from "react";
import { api } from "./api";
import { Busy, Note } from "./status";

type Check = { id: string; weight: number; passed: boolean | null; observed: string };
type Score = { score: number; checks: Check[] };
type Report = Score & { url: string; observed_at: string; origin: "live"; fetch_engine: string };
type Pack = Report & { before: Score; after: Score; changes: string[]; verification: string; zip_base64: string };

export function QuickScan() {
  const [url, setUrl] = useState("");
  const [report, setReport] = useState<Report>();
  const [pack, setPack] = useState<Pack>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function run(download: boolean) {
    setPending(true);
    setError("");
    setPack(undefined);
    if (!download) setReport(undefined);
    try {
      const value = url.trim();
      const target = value.includes("://") ? value : "https://" + value;
      if (download) {
        const result = await api<Pack>("/api/v1/quick/fix-pack", { url: target });
        const bytes = Uint8Array.from(atob(result.zip_base64), (char) => char.charCodeAt(0));
        const href = URL.createObjectURL(new Blob([bytes], { type: "application/zip" }));
        const link = document.createElement("a");
        link.href = href;
        link.download = "rankmemory-fix-pack.zip";
        link.click();
        setTimeout(() => URL.revokeObjectURL(href), 1000);
        setPack(result);
      } else {
        setReport(await api<Report>("/api/v1/quick/scan", { url: target }));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Quick scan failed.");
    } finally {
      setPending(false);
    }
  }

  return <section className="bento-card quick-scan">
    <h1>Quick SEO scan</h1>
    <p>Scan a public HTTPS homepage without registering a website. These eleven static HTML checks use their own heuristic score.</p>
    <form onSubmit={(e) => { e.preventDefault(); void run(false); }}>
      <label htmlFor="quick-url">Website URL</label>
      <div className="quick-input-row">
        <input id="quick-url" value={url} onChange={(e) => { setUrl(e.target.value); setReport(undefined); setPack(undefined); }} placeholder="https://example.com" required disabled={pending} />
        <button className="primary-pill" disabled={pending}>Run quick scan</button>
      </div>
    </form>
    {pending && <Busy />}
    {error && <Note error>{error}</Note>}
    {report && <div aria-live="polite">
      <h2>{report.score}/100 · Homepage checks</h2>
      <p>{report.url} · {report.fetch_engine} · {new Date(report.observed_at).toLocaleString()}</p>
      <ul className="quick-checks">{report.checks.map((check) => <li key={check.id}>
        <strong>{check.id.replaceAll("_", " ")}</strong><span>{check.passed === null ? "Unavailable" : check.passed ? "Pass" : "Review"} · {check.weight} points</span><small>{check.observed}</small>
      </li>)}</ul>
      <button className="primary-pill" onClick={() => void run(true)} disabled={pending}>Generate and download Fix Pack</button>
      <p>Download a fresh offline HTML simulation for human review. Continue in Overview for saved audits, AI recommendations and approval.</p>
    </div>}
    {pack && <Note>Local simulation {pack.before.score}/100 → {pack.after.score}/100. {pack.changes.length} proposed changes. {pack.verification} The live website is unchanged.</Note>}
  </section>;
}
