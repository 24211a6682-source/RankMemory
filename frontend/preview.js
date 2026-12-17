const form = document.querySelector("form");
const statusLine = document.querySelector("#status");
const results = document.querySelector("#results");

function add(parent, tag, text = "") {
  const child = document.createElement(tag);
  child.textContent = text;
  parent.append(child);
  return child;
}

function show(score, comparison) {
  const arms = [
    ["No history", comparison.without_history],
    ["Direct fixtures", comparison.direct],
    comparison.hindsight ? ["Hindsight", comparison.hindsight] : ["Mock retrieval", comparison.mock_retrieval]
  ];
  if (arms.some(([, plan]) => plan.digest !== score.digest || plan.audit_id !== score.audit_id))
    throw new Error("Snapshot mismatch.");
  const grid = add(results, "div");
  grid.className = "grid";
  for (const [name, value] of [
    ["Site", score.domain], ["Audit score", score.seo_score + " / 100"],
    ["Citation rate", score.citations.citation_rate == null ? "Unavailable" :
      (100 * score.citations.citation_rate).toFixed(1) + "%"],
    ["Snapshot", score.adapter + " · " + score.data_mode]
  ]) {
    const card = add(grid, "article");
    add(card, "small", name);
    add(card, "h3", value);
  }
  for (const source of score.sources)
    add(results, "p", [source.module, source.origin, source.status].join(" · "));
  for (const warning of score.warnings) add(results, "p", "Warning — " + warning);
  add(results, "h2", arms[2][0] + " compared with no history · " + comparison.without_history.model);
  add(results, "p", comparison.changed_actions === null ? "Comparison incomplete. No uplift estimate." :
    comparison.changed_actions.length + " advice changes · " + comparison.evidence_only.length + " evidence-only changes");
  for (const [label, plan] of arms) {
    const ids = plan.selected_ids || plan.selected.map(ref => ref.id);
    add(results, "p", label + " · " + (ids.join(", ") || "No experiments") +
      (plan.error ? " · Rejected — " + plan.error : " · " + plan.elapsed_ms + " ms"));
  }
  for (const [index, issue] of score.issues.entries()) {
    const section = add(results, "section");
    add(section, "h2", issue.title);
    add(section, "p", [issue.severity, issue.issue_id, issue.affected_url].join(" · "));
    const row = add(section, "div");
    row.className = "grid";
    for (const [label, plan] of arms) {
      const card = add(row, "article");
      add(card, "b", label);
      if (plan.error) {
        add(card, "p", "No validated advice available.");
        continue;
      }
      const action = plan.actions[index];
      add(card, "h3", action.advice);
      add(card, "p", action.rationale);
      add(card, "small", action.experiments.map(ref => ref.id).join(", ") || "Audit evidence only");
    }
  }
}

form.onsubmit = async event => {
  event.preventDefault();
  results.replaceChildren();
  const fields = new FormData(form);
  form.elements.token.value = "";
  const ids = ["workspace", "site", "audit"].map(key => fields.get(key).trim());
  if (!ids.every(id => /^[a-f0-9-]{36}$/i.test(id))) {
    statusLine.textContent = "Enter three valid UUIDs.";
    return;
  }
  const [workspace, site, audit] = ids;
  const path = "/api/v1/workspaces/" + workspace + "/websites/" + site + "/audits/" + audit;
  const button = form.querySelector("button");
  button.disabled = true;
  statusLine.textContent = "Loading preview…";
  try {
    async function load(suffix, method) {
      const response = await fetch(path + suffix, {
        method, redirect: "error", cache: "no-store",
        headers: {Authorization: "Bearer " + fields.get("token").trim()}
      });
      if (!response.ok) throw new Error();
      return response.json();
    }
    const comparison = await load("/comparison", "POST");
    show(await load("", "GET"), comparison);
    statusLine.textContent = "Preview only · No changes saved";
  } catch {
    results.replaceChildren();
    statusLine.textContent = "Preview unavailable. Check access and use a mock audit UUID.";
  } finally {
    button.disabled = false;
  }
};
