// Node 24+ DOM checks. Transpile the actual TSX without a browser or hosted credentials.
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";
import ts from "typescript";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
const dom = new JSDOM(readFileSync("index.html", "utf8"), {
  url: "https://example.invalid/",
});
const { window } = dom;
Object.assign(globalThis, {
  window,
  document: window.document,
  location: window.location,
  Element: window.Element,
  HTMLElement: window.HTMLElement,
  SVGElement: window.SVGElement,
  Node: window.Node,
  getComputedStyle: window.getComputedStyle,
});
window.matchMedia = () => ({
  matches: true,
  media: "(prefers-reduced-motion: reduce)",
  addEventListener: () => {},
  removeEventListener: () => {},
  addListener: () => {},
  removeListener: () => {},
});
registerHooks({
  resolve(name, ctx, next) {
    if (ctx.parentURL?.includes("/src/") && /^\.\/\w+$/.test(name))
      name += name === "./api" ? ".ts" : ".tsx";
    return next(name, ctx);
  },
  load(url, ctx, next) {
    if (url.endsWith(".css"))
      return { format: "module", source: "", shortCircuit: true };
    if (!/\.tsx?$/.test(url)) return next(url, ctx);
    const code = readFileSync(new URL(url), "utf8").replaceAll(
      "import.meta.env",
      "({})",
    );
    return {
      format: "module",
      shortCircuit: true,
      source: ts.transpileModule(code, {
        compilerOptions: {
          jsx: ts.JsxEmit.ReactJSX,
          module: ts.ModuleKind.ESNext,
          target: ts.ScriptTarget.ES2022,
        },
      }).outputText,
    };
  },
});
const { createElement: h } = await import("react");
const { createRoot } = await import("react-dom/client");
const { QueryClient, QueryClientProvider } =
  await import("@tanstack/react-query");
const { Executions, Overview, Recommendations } = await import("./src/panels.tsx");
const cache = new QueryClient({
  defaultOptions: { queries: { enabled: false, gcTime: Infinity } },
});
const mount = document.createElement("div");
document.body.append(mount);
const root = createRoot(mount);
const render = (component, props) =>
  root.render(h(QueryClientProvider, { client: cache }, h(component, props)));
const wait = async (check) => {
  for (let i = 0; i < 100; i++) {
    if (check()) return;
    await new Promise((r) => setTimeout(r, 15));
  }
  assert.fail(String(check));
};
const buttons = (text) =>
  Array.from(document.querySelectorAll("button")).filter((b) =>
    b.textContent.includes(text),
  );
const field = (label) => document.querySelector('[aria-label="' + label + '"]');
const type = (input, value) => {
  Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype,
    "value",
  ).set.call(input, value);
  input.dispatchEvent(new window.Event("input", { bubbles: true }));
};
const seed = (key, value) => cache.setQueryData(["/test", key], value);
seed("authority", { status: "authorized", can_execute: true });
seed("outcomes", []);
seed("executions", {
  audit_trail: [],
  executions: ["a", "b"].map((execution_id) => ({
    execution_id,
    status: "applied",
    change_hash: "abc",
    before_state: {},
    after_state: {},
  })),
});
render(Overview, {
  score: {
    audit_id: "a",
    digest: "d",
    domain: "vintagevibeevents.in",
    adapter: "real",
    analyzed_at: "2026-12-18T12:00:00Z",
    data_mode: "live",
    seo_score: 95,
    pages_crawled: 3,
    pages_discovered: 12,
    methodology: "static-1",
    warnings: [],
    metrics: { total_word_count: 1720 },
    technical: {
      https_enabled: true,
      mobile_viewport_present: true,
      robots_txt: { exists: true, allows_indexing: true },
      sitemap_xml: { exists: true, url_count: 12 },
    },
    pages: [
      {
        url: "https://www.vintagevibeevents.in/",
        is_homepage: true,
        status_code: 200,
        response_time_ms: 210,
        title: "Vintage Vibe Events",
        title_length: 19,
        meta_description_length: 150,
        canonical_url: "https://vintagevibeevents.in",
        word_count: 913,
        images_missing_alt: 0,
        has_json_ld: true,
      },
    ],
    issues: [],
    citations: { citation_rate: null, queries_tested_count: null },
    keywords: [],
    sources: [],
  },
  next: () => {},
});
await wait(() => mount.textContent.includes("Sitemap 12 URLs"));
assert(mount.textContent.includes("https://www.vintagevibeevents.in/"));
render(Executions, { sitePath: "/test", role: "owner", manage: true });
await wait(() => buttons("Record isolated").length === 2);
type(field("Rollback reason"), "First only");
buttons("Record isolated")[0].click();
await wait(() => field("Before SEO score"));
type(field("Before SEO score"), "67");
type(field("Outcome evidence"), "first evidence");
buttons("Record isolated")[1].click();
await wait(() => field("Before SEO score")?.value === "");
assert.equal(field("Outcome evidence").value, "");
assert.deepEqual(
  Array.from(
    document.querySelectorAll('[aria-label="Rollback reason"]'),
    (e) => e.value,
  ),
  ["First only", ""],
);
buttons("Record isolated")[0].click();
await wait(() => field("Before SEO score")?.value === "67");
assert.equal(field("Outcome evidence").value, "first evidence");
seed("plans", [
  {
    analysis_id: "other",
    status: "approved",
    proposal: { issue_title: "Wrong audit" },
  },
]);
render(Recommendations, {
  sitePath: "/test",
  score: { audit_id: "a", issues: [{}] },
  manage: true,
  analyst: true,
});
await wait(() => mount.textContent.includes("No active proposals"));
assert(!mount.textContent.includes("Wrong audit"));
render(Recommendations, {
  sitePath: "/test",
  path: "/test/audits/a",
  score: { audit_id: "a", digest: "digest", issues: [{}] },
  manage: true,
  analyst: true,
  mode: "groq",
});
await wait(() => field("Model"));
assert.deepEqual(
  Array.from(field("Model").options, (o) => o.value),
  ["gpt-oss", "nemotron", "kimi"],
);
for (const [label, value] of [
  ["Model", "kimi"],
  ["Memory mode", "direct"],
]) {
  const select = field(label);
  select.value = value;
  select.dispatchEvent(new window.Event("change", { bubbles: true }));
  await wait(() => field(label).value === value);
}
assert.equal(buttons("Compare models").length, 1);
assert.equal(buttons("Compare memory").length, 1);
const { ComparisonResults } = await import("./src/intelligence.tsx");
const arms = ["none", "direct", "hindsight"].map((history) => ({
  history,
  provider: "nvidia",
  model: "kimi",
  available: history === "none" ? 0 : 1,
  elapsed_ms: 100,
  actions: [
    {
      issue: "meta",
      choice: "description",
      advice: "Review",
      rationale: "Test",
      references: history === "none" ? [] : ["synthetic-id"],
    },
  ],
}));
render(ComparisonResults, { result: { kind: "memory", digest: "test", arms } });
await wait(() => mount.textContent.includes("1 with evidence changes only"));
assert.equal(buttons("Approve").length, 0);
render(ComparisonResults, {
  result: {
    kind: "memory",
    digest: "test",
    arms: [arms[0], arms[1], { ...arms[2], error: "nvidia_timeout" }],
  },
});
await wait(() => mount.textContent.includes("2 of 3 validated"));
assert(!mount.textContent.includes("with evidence changes only"));
console.log(
  "PASS model and memory selectors, evidence-only ties and failed arms",
);
const { Workflow } = await import("./src/workflow.tsx");
cache.setDefaultOptions({ queries: { staleTime: Infinity, gcTime: Infinity } });
seed("plans", [
  { analysis_id: "audit2", status: "expired" },
  {
    analysis_id: "audit1",
    approval: { decision: "approved" },
    execution: { execution_id: "one", status: "rolled_back" },
  },
]);
seed("outcomes", [{ execution_id: "one", experiment_id: "exp" }]);
seed("recall", [{ kind: "optimization_outcome", reference: "other" }]);
render(Workflow, { path: "/test", id: "audit1", tab: 0, go: () => {} });
await wait(() => mount.querySelectorAll(".recorded").length === 5);
assert(mount.querySelector("[aria-current]").textContent.includes("Memory"));
seed("recall", [{ kind: "optimization_outcome", reference: "exp" }]);
await wait(() => mount.querySelectorAll(".recorded").length === 6);
render(Workflow, { path: "/test", id: "audit2", tab: 0, go: () => {} });
await wait(() => mount.querySelectorAll(".recorded").length === 1);
console.log("PASS audit milestones and matching recall only");
root.unmount();
mount.remove();
cache.clear();
console.log("PASS execution drafts, rollback reasons and audit scope");
const runs = ["learning.json", "learning-initial.json"].map((file) =>
  JSON.parse(readFileSync(file, "utf8")),
);
const calls = [];
globalThis.fetch = async (path, options) => {
  calls.push(path);
  assert.equal(path, "/preview/learning");
  assert(!options.headers.has("Authorization"));
  return Response.json(runs);
};
window.history.replaceState(null, "", "/comparison");
await import("./src/main.tsx");
await wait(() => document.body.textContent.includes("Synthetic trial"));
for (const text of [
  "Recorded replay",
  "No memory",
  "Direct history",
  "Hindsight",
])
  assert(document.body.textContent.includes(text));
assert(!document.body.textContent.includes("Welcome back"));
assert(!document.body.textContent.includes("Sign out"));
const selector = field("Recording");
selector.value = "1";
selector.dispatchEvent(new window.Event("change", { bubbles: true }));
await wait(() =>
  document.body.textContent.includes(
    new Date(runs[1].recorded).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    }),
  ),
);
assert.deepEqual(calls, ["/preview/learning"]);
const axe = (await import("axe-core")).default;
const audit = await axe.run(document, {
  rules: { "color-contrast": { enabled: false } },
});
assert.deepEqual(
  audit.violations.map((v) => v.id),
  [],
);
console.log("PASS public replay switch, no private calls, DOM accessibility");
// Inspect declared breakpoints in CSSOM. jsdom does not measure pixels.
const style = document.createElement("style");
style.textContent = readFileSync("src/style.css", "utf8").replace(
  '@import "tailwindcss";',
  "",
);
document.head.append(style);
function grid(selector, width) {
  let result = "";
  function visit(rules) {
    for (const rule of rules) {
      if (rule.media) {
        const limit = rule.conditionText.match(/max-width:\s*(\d+)px/);
        if (limit && width <= Number(limit[1])) visit(rule.cssRules);
      } else if (
        rule.selectorText
          ?.split(",")
          .map((s) => s.trim())
          .includes(selector)
      ) {
        const value = rule.style.getPropertyValue("grid-template-columns");
        if (value) result = value;
      }
    }
  }
  visit(style.sheet.cssRules);
  return result;
}
for (const width of [320, 390, 660, 768, 1024, 1440]) {
  assert(
    grid(".workflow ol", width).startsWith(
      width <= 1060 ? "repeat(3" : "repeat(6",
    ),
  );
  assert(grid(".trio", width).startsWith(width <= 660 ? "1fr" : "repeat(3"));
  assert(grid(".diff", width).startsWith(width <= 660 ? "1fr" : "repeat(2"));
}
console.log("PASS responsive workflow, comparison and preview CSS breakpoints");
window.close();
process.exit(0);
