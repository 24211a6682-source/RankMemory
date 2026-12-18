import { useState } from "react";
import { date, type HistoryItem, type Issue, type PageSummary, type TechnicalSummary } from "./api";
import { CountUp } from "./effects";

function shortPath(rawUrl: string): string {
  try {
    const u = new URL(rawUrl);
    return u.pathname === "/" ? "/" : u.pathname.replace(/\/$/, "");
  } catch {
    return rawUrl;
  }
}

export function CrawlCoverageChart({
  pages,
  pagesDiscovered,
  issues,
  technical,
}: {
  pages?: PageSummary[];
  pagesDiscovered?: number;
  issues: Issue[];
  technical?: TechnicalSummary;
}) {
  const [metric, setMetric] = useState<"words" | "latency" | "score">("words");
  const [hovered, setHovered] = useState<number | null>(null);

  if (!pages || !pages.length) {
    return (
      <section className="bento-card span-8" aria-label="Crawl coverage visualization">
        <div className="card-head">
          <div>
            <h2>Crawl coverage &amp; page telemetry</h2>
            <p>Observed metrics across crawled HTML pages</p>
          </div>
        </div>
        <div className="empty-viz">
          <p>
            Detailed per-page telemetry is unavailable for this snapshot. Run a real audit to inspect crawled pages, response latency, and word density.
          </p>
        </div>
      </section>
    );
  }

  const pageScores = pages.map((p) => {
    const pageIssues = issues.filter((i) => i.affected_url === p.url);
    const penalty = pageIssues.reduce((acc, i) => acc + (i.severity === "high" ? 15 : 10), 0);
    return {
      ...p,
      path: shortPath(p.url),
      pageScore: Math.max(0, 100 - penalty),
      issueCount: pageIssues.length,
    };
  });

  const values = pageScores.map((p) =>
    metric === "words" ? p.word_count : metric === "latency" ? p.response_time_ms : p.pageScore,
  );
  const rawMax = Math.max(1, ...values);
  const targetLine = metric === "words" ? 250 : metric === "latency" ? 500 : 90;
  const ceiling = metric === "score" ? 100 : Math.max(rawMax * 1.15, targetLine * 1.25);

  const avgWords = Math.round(
    pageScores.reduce((sum, p) => sum + p.word_count, 0) / pageScores.length,
  );
  const avgMs = Math.round(
    pageScores.reduce((sum, p) => sum + p.response_time_ms, 0) / pageScores.length,
  );
  const sitemapTotal = technical?.sitemap_xml?.url_count;
  const coveragePct =
    sitemapTotal && sitemapTotal > 0
      ? Math.min(100, Math.round((pageScores.length / sitemapTotal) * 100))
      : pagesDiscovered && pagesDiscovered > 0
        ? Math.min(100, Math.round((pageScores.length / pagesDiscovered) * 100))
        : 100;

  const activeIdx = hovered !== null && hovered < pageScores.length ? hovered : 0;
  const activePage = pageScores[activeIdx];
  const chartHeight = 190;
  const chartWidth = 640;
  const padX = 34;
  const padTop = 18;
  const padBottom = 34;
  const plotH = chartHeight - padTop - padBottom;
  const slotW = (chartWidth - padX * 2) / pageScores.length;
  const barW = Math.min(68, Math.max(28, slotW * 0.56));
  const targetY = padTop + plotH * (1 - Math.min(1, targetLine / ceiling));

  return (
    <section className="bento-card span-8" aria-label="Crawl coverage visualization">
      <div className="card-head">
        <div>
          <h2>Crawl coverage &amp; page telemetry</h2>
          <p>
            Across {pageScores.length} crawled {pageScores.length === 1 ? "page" : "pages"}
            {pagesDiscovered ? ` · ${pagesDiscovered} discovered` : ""} — hover bars for per-page evidence
          </p>
        </div>
        <div className="seg-pills" role="group" aria-label="Telemetry metric">
          {(
            [
              ["words", "Words"],
              ["latency", "Latency"],
              ["score", "Score"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={metric === key ? "seg-active" : ""}
              onClick={() => setMetric(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="chart-wrap">
        {hovered !== null && pageScores[hovered] && (
          <div className="chart-tooltip" role="status">
            <strong>{pageScores[hovered].path}</strong>
            <span>
              HTTP {pageScores[hovered].status_code} · {pageScores[hovered].word_count} words ·{" "}
              {pageScores[hovered].response_time_ms} ms · Title {pageScores[hovered].title_length} ch ·{" "}
              {pageScores[hovered].issueCount} {pageScores[hovered].issueCount === 1 ? "issue" : "issues"}
            </span>
          </div>
        )}
        <svg
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
          className="viz-svg"
          role="img"
          aria-label="Crawled page metric bars"
        >
          <defs>
            <pattern id="cyanStripe" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="8" height="8" fill="#72D5EE" />
              <line x1="0" y1="0" x2="0" y2="8" stroke="#53B8D3" strokeWidth="3" />
            </pattern>
            <pattern id="warnStripe" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="8" height="8" fill="#E9AD72" />
              <line x1="0" y1="0" x2="0" y2="8" stroke="#C98A4E" strokeWidth="3" />
            </pattern>
          </defs>

          {[0, 0.5, 1].map((step) => {
            const y = padTop + plotH * step;
            const val = Math.round(ceiling * (1 - step));
            return (
              <g key={step}>
                <line x1={padX} x2={chartWidth - padX} y1={y} y2={y} stroke="#333838" strokeWidth="1" />
                <text x={padX - 8} y={y + 4} textAnchor="end" className="axis-label">
                  {val}
                </text>
              </g>
            );
          })}

          <line
            x1={padX}
            x2={chartWidth - padX}
            y1={targetY}
            y2={targetY}
            stroke="#A5AAAA"
            strokeDasharray="4 4"
            strokeOpacity="0.55"
          />
          <text x={chartWidth - padX} y={targetY - 6} textAnchor="end" className="axis-label">
            {metric === "words" ? "250 word floor" : metric === "latency" ? "500 ms target" : "90 target"}
          </text>

          {pageScores.map((p, i) => {
            const val = values[i];
            const ratio = Math.min(1, Math.max(0.06, val / ceiling));
            const h = plotH * ratio;
            const x = padX + i * slotW + (slotW - barW) / 2;
            const y = padTop + plotH - h;
            const flagged =
              (metric === "words" && p.word_count < 250) ||
              (metric === "latency" && p.response_time_ms > 500) ||
              (metric === "score" && p.pageScore < 90);
            const isSelected = hovered === i || (hovered === null && p.is_homepage);
            const fill = flagged
              ? isSelected
                ? "url(#warnStripe)"
                : "#E9AD72"
              : isSelected
                ? "url(#cyanStripe)"
                : "#333838";
            return (
              <g
                key={p.url}
                className="bar-group"
                tabIndex={0}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(i)}
                onBlur={() => setHovered(null)}
              >
                <rect
                  x={x}
                  y={y}
                  width={barW}
                  height={h}
                  rx="10"
                  fill={fill}
                  stroke={isSelected ? "#F1F2EB" : "transparent"}
                  strokeWidth="1.5"
                />
                <text x={x + barW / 2} y={y - 6} textAnchor="middle" className="bar-val">
                  {metric === "latency" ? `${val}ms` : val}
                </text>
                <text x={x + barW / 2} y={chartHeight - 10} textAnchor="middle" className="axis-label">
                  {p.path.length > 16 ? p.path.slice(0, 15) + "…" : p.path}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="sub-strip">
        <div className="sub-tile">
          <small>Selected page</small>
          <strong>{activePage.path}</strong>
          <span>HTTP {activePage.status_code}</span>
        </div>
        <div className="sub-tile focal">
          <small>Sitemap / crawl scope</small>
          <strong>
            {pageScores.length} of {sitemapTotal ?? pagesDiscovered ?? pageScores.length}
          </strong>
          <span className="pill-dark">{coveragePct}% sampled</span>
        </div>
        <div className="sub-tile">
          <small>Avg copy depth</small>
          <strong>{avgWords} words</strong>
          <span>{avgWords >= 250 ? "Healthy depth" : "Short copy"}</span>
        </div>
        <div className="sub-tile">
          <small>Avg response</small>
          <strong>{avgMs} ms</strong>
          <span>Static HTML TTFB</span>
        </div>
      </div>
    </section>
  );
}

export function ScoreGauge({
  score,
  methodology,
  issues,
  pagesCrawled,
  sitemapCount,
  adapter,
}: {
  score: number;
  methodology: string;
  issues: Issue[];
  pagesCrawled: number;
  sitemapCount?: number | null;
  adapter: string;
}) {
  const highCount = issues.filter((i) => i.severity === "high").length;
  const medCount = issues.filter((i) => i.severity === "medium").length;
  const arcColor = score >= 85 ? "#72D5EE" : score >= 65 ? "#E9AD72" : "#E57373";

  return (
    <section className="bento-card span-4 gauge-card" aria-label="SEO score gauge">
      <div className="card-head">
        <div>
          <h2>SEO score</h2>
          <p>
            Methodology: {methodology} · {adapter}
          </p>
        </div>
        <span className="live-tag">
          <span className="dot-live" />
          {adapter === "real" ? "Live HTML" : "Fixture"}
        </span>
      </div>

      <div className="gauge-center">
        <svg viewBox="0 0 120 120" role="img" aria-label={`SEO score ${score} out of 100`}>
          <circle cx="60" cy="60" r="48" fill="none" stroke="#333838" strokeWidth="10" />
          <circle
            cx="60"
            cy="60"
            r="48"
            fill="none"
            pathLength="100"
            strokeDasharray={`${Math.max(2, score)} 100`}
            stroke={arcColor}
            strokeWidth="10"
            strokeLinecap="round"
            transform="rotate(-90 60 60)"
          />
        </svg>
        <div className="gauge-readout">
          <strong>
            <CountUp value={score} />
          </strong>
          <small>out of 100</small>
        </div>
      </div>

      <div className="gauge-legend">
        <div>
          <span className="leg-dot" style={{ background: "#72D5EE" }} />
          <span>Pages</span>
          <strong>{pagesCrawled}</strong>
        </div>
        <div>
          <span className="leg-dot" style={{ background: "#E9AD72" }} />
          <span>Medium</span>
          <strong>{medCount}</strong>
        </div>
        <div>
          <span className="leg-dot" style={{ background: "#E57373" }} />
          <span>High</span>
          <strong>{highCount}</strong>
        </div>
        <div>
          <span className="leg-dot" style={{ background: "#A5AAAA" }} />
          <span>Sitemap</span>
          <strong>{sitemapCount ?? "—"}</strong>
        </div>
      </div>
    </section>
  );
}

export function ScoreTrendChart({ items }: { items: HistoryItem[] }) {
  const [hovered, setHovered] = useState<number | null>(null);
  if (!items.length) {
    return (
      <div className="empty-viz">
        <p>No audit snapshots recorded yet to plot historical score trends.</p>
      </div>
    );
  }
  const ordered = [...items].slice(0, 12).reverse();
  const w = 920;
  const h = 190;
  const padX = 40;
  const padY = 24;
  const plotW = w - padX * 2;
  const plotH = h - padY * 2;
  const points = ordered.map((item, idx) => {
    const x = ordered.length === 1 ? w / 2 : padX + (idx / (ordered.length - 1)) * plotW;
    const y = padY + plotH * (1 - item.score / 100);
    return { ...item, x, y };
  });
  const polyline = points.map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <div className="chart-wrap">
      {hovered !== null && points[hovered] && (
        <div className="chart-tooltip" role="status">
          <strong>Score {points[hovered].score}/100</strong>
          <span>
            {date(points[hovered].observed_at)} · {points[hovered].mode}
          </span>
        </div>
      )}
      <svg viewBox={`0 0 ${w} ${h}`} className="viz-svg trend-svg" role="img" aria-label="Audit score trend">
        {[0, 50, 100].map((v) => {
          const y = padY + plotH * (1 - v / 100);
          return (
            <g key={v}>
              <line x1={padX} x2={w - padX} y1={y} y2={y} stroke="#333838" strokeWidth="1" />
              <text x={padX - 8} y={y + 4} textAnchor="end" className="axis-label">
                {v}
              </text>
            </g>
          );
        })}
        {points.length === 1 && (
          <g>
            <line
              x1={padX}
              x2={w - padX}
              y1={points[0].y}
              y2={points[0].y}
              stroke="rgba(114, 213, 238, 0.35)"
              strokeWidth="1.5"
              strokeDasharray="4 4"
            />
            <text x={points[0].x} y={Math.max(16, points[0].y - 12)} textAnchor="middle" className="bar-val">
              {points[0].score}/100 (baseline snapshot)
            </text>
          </g>
        )}
        {points.length > 1 && (
          <polyline fill="none" stroke="#72D5EE" strokeWidth="2.5" strokeLinejoin="round" points={polyline} />
        )}
        {points.map((p, idx) => (
          <circle
            key={p.id}
            cx={p.x}
            cy={p.y}
            r={hovered === idx ? 7 : 5.5}
            fill={hovered === idx ? "#F1F2EB" : "#72D5EE"}
            stroke="#191B1B"
            strokeWidth="2"
            tabIndex={0}
            onMouseEnter={() => setHovered(idx)}
            onMouseLeave={() => setHovered(null)}
            onFocus={() => setHovered(idx)}
            onBlur={() => setHovered(null)}
          />
        ))}
      </svg>
    </div>
  );
}
