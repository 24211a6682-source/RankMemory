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
  HTMLElement: window.HTMLElement,
});
window.matchMedia = () => ({ matches: true });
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
const { Executions, Recommendations } = await import("./src/panels.tsx");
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
root.unmount();
mount.remove();
cache.clear();
console.log("PASS execution drafts, rollback reasons and audit scope");
