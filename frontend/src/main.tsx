import { Workflow } from "./workflow";
import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import {
  Layers3,
  ArrowRight,
  LayoutDashboard,
  BrainCircuit,
  FlaskConical,
  Lightbulb,
  Plus,
  Pencil,
  Trash2,
  Globe2,
  ScanLine,
  Menu,
  X,
  LoaderCircle,
  ChevronRight,
  Building2,
  ShieldCheck,
  PlayCircle,
} from "lucide-react";
import {
  api,
  date,
  ensureDemoSession,
  type DemoSession,
  type Space,
  type Sites,
  type WorkspaceSummary,
  type WebsiteSummary,
  type HistoryItem,
  type Score,
} from "./api";
import { Overview, Recommendations, Executions, Timeline, Lab } from "./panels";
import { Busy, Note } from "./status";
import "./style.css";

const base = "/api/v1/workspaces";
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false, staleTime: 30000 },
    mutations: { retry: false },
  },
});
function Brand() {
  return (
    <div className="brand">
      <Layers3 />
      RankMemory
    </div>
  );
}

const nav = [
  ["Overview", LayoutDashboard],
  ["Recommendations", Lightbulb],
  ["Executions", PlayCircle],
  ["Memory timeline", BrainCircuit],
  ["Comparison lab", FlaskConical],
] as const;

type DialogKind =
  | ""
  | "workspace"
  | "rename-workspace"
  | "delete-workspace"
  | "website"
  | "edit-website"
  | "delete-website";

function parseHttpsOrigin(raw: string): string {
  const value = raw.trim();
  const url = new URL(value.includes("://") ? value : "https://" + value);
  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    url.port
  )
    throw Error("Enter only a public HTTPS domain.");
  return url.origin;
}

function Shell({ demo }: { demo: DemoSession }) {
  const cache = useQueryClient();
  const [tab, setTab] = useState(0),
    [open, toggle] = useState(false);
  const [ws, setWs] = useState(""),
    [site, setSite] = useState(""),
    [dialog, setDialog] = useState<DialogKind>("");
  const [saved, setSaved] = useState("");
  const [formValue, setFormValue] = useState("");
  const [formName, setFormName] = useState("");

  const spaces = useQuery({
    queryKey: [base],
    queryFn: () => api<Space[]>(base),
  });
  const workspace = spaces.data?.find((s) => s.id === ws) || spaces.data?.[0];
  const wsPath = workspace ? base + "/" + workspace.id : "";
  const sitesPath = wsPath + "/websites";
  const sites = useQuery({
    queryKey: [sitesPath],
    enabled: !!workspace,
    queryFn: () => api<Sites>(sitesPath),
  });
  const website =
    sites.data?.sites.find((s) => s.id === site) || sites.data?.sites[0];
  const manage = ["admin", "owner"].includes(sites.data?.role || "");
  const owner = sites.data?.role === "owner";

  const wsSummary = useQuery({
    queryKey: [wsPath, "summary"],
    enabled: dialog === "delete-workspace" && !!workspace,
    queryFn: () => api<WorkspaceSummary>(wsPath + "/summary"),
  });
  const siteSummary = useQuery({
    queryKey: [sitesPath, website?.id, "summary"],
    enabled: dialog === "delete-website" && !!workspace && !!website,
    queryFn: () =>
      api<WebsiteSummary>(sitesPath + "/" + website!.id + "/summary"),
  });

  const action = useMutation({
    mutationFn: async () => {
      if (dialog === "workspace") {
        const name = formValue.trim();
        if (!name) throw Error("Workspace name is required.");
        return { kind: "create-ws", ...(await api<{ id: string }>(base, { name })) };
      }
      if (dialog === "rename-workspace" && workspace) {
        const name = formValue.trim();
        if (!name) throw Error("Workspace name is required.");
        return {
          kind: "rename-ws",
          ...(await api<{ id: string; name: string }>(wsPath, { name }, "PATCH")),
        };
      }
      if (dialog === "delete-workspace" && workspace) {
        return {
          kind: "delete-ws",
          ...(await api<{
            deleted: boolean;
            websites_removed: number;
            audits_archived: number;
          }>(wsPath, undefined, "DELETE")),
        };
      }
      if (dialog === "website" && workspace) {
        const url = parseHttpsOrigin(formValue);
        const name = formName.trim() || null;
        return {
          kind: "create-site",
          ...(await api<{ id: string }>(sitesPath, { url, ...(name ? { name } : {}) })),
        };
      }
      if (dialog === "edit-website" && workspace && website) {
        const url = parseHttpsOrigin(formValue);
        const name = formName.trim() || null;
        return {
          kind: "edit-site",
          ...(await api<{ id: string; domain: string; name: string | null }>(
            sitesPath + "/" + website.id,
            { name, ...(url !== "https://" + website.domain ? { url } : {}) },
            "PATCH",
          )),
        };
      }
      if (dialog === "delete-website" && workspace && website) {
        return {
          kind: "delete-site",
          ...(await api<{ removed: boolean; domain: string }>(
            sitesPath + "/" + website.id,
            undefined,
            "DELETE",
          )),
        };
      }
      throw Error("Invalid action.");
    },
    onSuccess: async (res) => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: [base] }),
        workspace
          ? cache.invalidateQueries({ queryKey: [sitesPath] })
          : Promise.resolve(),
      ]);
      if (res.kind === "create-ws" && "id" in res) {
        setWs(res.id);
        setSite("");
        setSaved("Workspace created.");
      } else if (res.kind === "rename-ws") {
        setSaved("Workspace renamed.");
      } else if (res.kind === "delete-ws") {
        setWs("");
        setSite("");
        setSaved("Workspace deleted and associated test data archived.");
      } else if (res.kind === "create-site" && "id" in res) {
        setSite(res.id);
        setSaved("Website registered.");
      } else if (res.kind === "edit-site") {
        setSaved("Website details updated.");
      } else if (res.kind === "delete-site") {
        setSite("");
        setSaved("Website removed and Hindsight test memory cleaned.");
      }
      setTab(0);
      setDialog("");
      toggle(false);
    },
  });

  useEffect(() => {
    if (!open || dialog) return;
    function close(event: KeyboardEvent) {
      if (event.key === "Escape") {
        toggle(false);
        document.getElementById("menu")?.focus();
      }
    }
    document.addEventListener("keydown", close);
    return () => document.removeEventListener("keydown", close);
  }, [open, dialog]);

  function openDialog(kind: DialogKind) {
    action.reset();
    if (kind === "workspace") {
      setFormValue("");
      setFormName("");
    } else if (kind === "rename-workspace") {
      setFormValue(workspace?.name || "");
      setFormName("");
    } else if (kind === "website") {
      setFormValue("");
      setFormName("");
    } else if (kind === "edit-website" && website) {
      setFormValue("https://" + website.domain);
      setFormName(website.name || "");
    }
    setDialog(kind);
  }

  const error = spaces.error || sites.error;
  return (
    <div className="shell">
      {open && (
        <button
          className="shade lg:hidden"
          aria-label="Close navigation"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <Brand />
        <div className="picker">
          <Building2 />
          <select
            aria-label="Workspace"
            disabled={!workspace}
            value={workspace?.id || ""}
            onChange={(e) => {
              setWs(e.target.value);
              setSite("");
              setTab(0);
              toggle(false);
            }}
          >
            {!workspace && <option value="">No workspace</option>}
            {spaces.data?.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>
        <div className="ws-actions" aria-label="Workspace actions">
          <button
            type="button"
            className="icon-btn"
            aria-label="New workspace"
            title="Create workspace"
            onClick={() => openDialog("workspace")}
          >
            <Plus /> Create
          </button>
          <button
            type="button"
            className="icon-btn"
            aria-label="Rename workspace"
            title="Rename workspace"
            disabled={!workspace || !owner}
            onClick={() => openDialog("rename-workspace")}
          >
            <Pencil /> Rename
          </button>
          <button
            type="button"
            className="icon-btn danger"
            aria-label="Delete workspace"
            title="Delete workspace"
            disabled={!workspace || !owner}
            onClick={() => openDialog("delete-workspace")}
          >
            <Trash2 /> Delete
          </button>
        </div>
        <div className="eyebrow mt-6">Workspace</div>
        <nav>
          {nav.map(([name, Icon], i) => (
            <button
              className={i === tab ? "active" : ""}
              key={name}
              onClick={() => {
                setTab(i);
                toggle(false);
              }}
            >
              <Icon />
              {name}
            </button>
          ))}
        </nav>
        <div className="eyebrow flex items-center justify-between mt-8">
          Websites{" "}
          {workspace && manage && (
            <button aria-label="Add website" onClick={() => openDialog("website")}>
              <Plus />
            </button>
          )}
        </div>
        <div className="siteList">
          {workspace && sites.data && !sites.data.sites.length && (
            <small className="block px-3 py-1">No websites registered yet.</small>
          )}
          {sites.data?.sites.map((s) => (
            <div
              key={s.id}
              className={"site-item " + (website === s ? "selected" : "")}
            >
              <button
                type="button"
                className="site-select"
                onClick={() => {
                  setSite(s.id);
                  setTab(0);
                  toggle(false);
                }}
              >
                <Globe2 />
                <span className="min-w-0 text-left">
                  <span className="block truncate">{s.name || s.domain}</span>
                  {s.name && <small className="block truncate">{s.domain}</small>}
                </span>
              </button>
              {manage && website === s && (
                <div className="site-item-actions">
                  <button
                    type="button"
                    aria-label="Edit website details"
                    title="Edit website details"
                    onClick={() => openDialog("edit-website")}
                  >
                    <Pencil />
                  </button>
                  <button
                    type="button"
                    className="danger"
                    aria-label="Remove website"
                    title="Remove website"
                    onClick={() => openDialog("delete-website")}
                  >
                    <Trash2 />
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
        <div className="account">
          <span className="avatar" aria-hidden="true">
            <ShieldCheck />
          </span>
          <div className="min-w-0">
            <div className="truncate">Restricted Demo</div>
            <small>
              {sites.data?.role || "demo"} · {demo.environment} sandbox
            </small>
          </div>
        </div>
      </aside>
      <main className="content">
        <header>
          <div className="lg:hidden">
            <button
              id="menu"
              aria-expanded={open}
              aria-label="Open navigation"
              onClick={() => toggle(true)}
            >
              <Menu />
            </button>
          </div>
          <span className="truncate">{workspace?.name || "RankMemory"}</span>
          {website && (
            <>
              <ChevronRight />
              <span className="truncate hidden sm:inline">
                {website.name || website.domain}
              </span>
            </>
          )}
          <ChevronRight />
          <strong>{nav[tab][0]}</strong>
          <span className="badge ml-auto">
            <ShieldCheck />
            Demo · {demo.environment} sandbox
          </span>
        </header>
        <div className="page">
          {saved && (
            <Note>
              {saved} <button onClick={() => setSaved("")}>Dismiss</button>
            </Note>
          )}
          {tab === 4 ? (
            <Lab />
          ) : error ? (
            <Note error>
              {error.message}{" "}
              <button onClick={() => cache.invalidateQueries()}>Retry</button>
            </Note>
          ) : spaces.isPending || (workspace && sites.isPending) ? (
            <Busy />
          ) : !workspace || !website ? (
            <div className="blank">
              <Globe2 />
              <h1>
                {workspace ? "Add your first website" : "Create a workspace"}
              </h1>
              <p>
                {workspace
                  ? "Register a public HTTPS URL to run real SEO audits, generate grounded recommendations, and learn with Hindsight."
                  : "Group your websites, audit snapshots, and Hindsight memory banks in one place."}
              </p>
              {!workspace || manage ? (
                <button
                  className="primary"
                  onClick={() => openDialog(workspace ? "website" : "workspace")}
                >
                  <Plus />
                  {workspace ? "Add website" : "Create workspace"}
                </button>
              ) : (
                <Note>Ask a workspace manager to register a site.</Note>
              )}
            </div>
          ) : (
            <Site
              key={sitesPath + website.id}
              path={sitesPath + "/" + website.id}
              domain={website.domain}
              displayName={website.name}
              tab={tab}
              sites={sites.data!}
              go={setTab}
              manage={manage}
              onEditSite={() => openDialog("edit-website")}
              onDeleteSite={() => openDialog("delete-website")}
            />
          )}
        </div>
      </main>
      {dialog && (
        <dialog
          className="overlay"
          aria-label={dialog}
          ref={openModal}
          onCancel={(event) => {
            event.preventDefault();
            if (!action.isPending) setDialog("");
          }}
        >
          <form
            className="card modal"
            onSubmit={(e) => {
              e.preventDefault();
              action.mutate();
            }}
          >
            <div className="flex justify-between">
              <h2>
                {dialog === "workspace"
                  ? "Create workspace"
                  : dialog === "rename-workspace"
                    ? "Rename workspace"
                    : dialog === "delete-workspace"
                      ? "Delete workspace"
                      : dialog === "website"
                        ? "Add website"
                        : dialog === "edit-website"
                          ? "Edit website details"
                          : "Remove website"}
              </h2>
              <button
                type="button"
                aria-label="Close"
                disabled={action.isPending}
                onClick={() => setDialog("")}
              >
                <X />
              </button>
            </div>
            {(dialog === "workspace" || dialog === "rename-workspace") && (
              <label>
                Workspace name
                <input
                  autoFocus
                  name="value"
                  value={formValue}
                  onChange={(e) => setFormValue(e.target.value)}
                  placeholder="Team or project name"
                  maxLength={120}
                  required
                />
              </label>
            )}
            {(dialog === "website" || dialog === "edit-website") && (
              <>
                <label>
                  Display name (optional)
                  <input
                    name="siteName"
                    value={formName}
                    onChange={(e) => setFormName(e.target.value)}
                    placeholder="e.g. Vintage Vibe Events"
                    maxLength={120}
                  />
                </label>
                <label>
                  Website URL
                  <input
                    autoFocus={dialog === "website"}
                    name="value"
                    value={formValue}
                    onChange={(e) => setFormValue(e.target.value)}
                    placeholder="https://vintagevibeevents.in"
                    maxLength={300}
                    required
                  />
                </label>
                <p>
                  {dialog === "edit-website"
                    ? "Display labels update anytime. Domains with recorded audits are locked to preserve Hindsight bank lineage."
                    : "Registration uses the public HTTPS hostname from your URL and prevents duplicates within the same workspace."}
                </p>
              </>
            )}
            {dialog === "delete-workspace" && (
              <div className="mt-4">
                <p>
                  Deleting <strong>{workspace?.name}</strong> archives the workspace and cleans up associated test Hindsight banks.
                </p>
                {wsSummary.isLoading ? (
                  <Busy />
                ) : wsSummary.data ? (
                  <Note>
                    Affected records: <strong>{wsSummary.data.websites_count}</strong>{" "}
                    websites, <strong>{wsSummary.data.audits_count}</strong> audits,{" "}
                    <strong>
                      {wsSummary.data.recommendations_count +
                        wsSummary.data.executions_count +
                        wsSummary.data.outcomes_count}
                    </strong>{" "}
                    historical records (recommendations, executions, outcomes).
                  </Note>
                ) : null}
              </div>
            )}
            {dialog === "delete-website" && (
              <div className="mt-4">
                <p>
                  Removing <strong>{website?.domain}</strong> archives its snapshots and deletes its isolated test Hindsight memory bank.
                </p>
                {siteSummary.isLoading ? (
                  <Busy />
                ) : siteSummary.data ? (
                  <Note>
                    Affected records: <strong>{siteSummary.data.audits_count}</strong>{" "}
                    audits,{" "}
                    <strong>
                      {siteSummary.data.recommendations_count +
                        siteSummary.data.executions_count +
                        siteSummary.data.outcomes_count}
                    </strong>{" "}
                    historical records.
                  </Note>
                ) : null}
              </div>
            )}
            {action.error && <Note error>{action.error.message}</Note>}
            <div className="flex gap-2 justify-end mt-5">
              <button
                type="button"
                className="secondary"
                disabled={action.isPending}
                onClick={() => setDialog("")}
              >
                Cancel
              </button>
              <button
                className={
                  dialog.startsWith("delete") ? "primary danger-btn" : "primary"
                }
                disabled={action.isPending}
              >
                {action.isPending
                  ? "Working…"
                  : dialog === "delete-workspace"
                    ? "Confirm delete workspace"
                    : dialog === "delete-website"
                      ? "Confirm remove website"
                      : "Save"}
                <ArrowRight />
              </button>
            </div>
          </form>
        </dialog>
      )}
    </div>
  );
}

function Site({
  path,
  domain,
  displayName,
  tab,
  sites,
  go,
  manage,
  onEditSite,
  onDeleteSite,
}: {
  path: string;
  domain: string;
  displayName?: string;
  tab: number;
  sites: Sites;
  go: (n: number) => void;
  manage: boolean;
  onEditSite: () => void;
  onDeleteSite: () => void;
}) {
  const [chosen, choose] = useState("");
  const [maxPages, setMaxPages] = useState(3);
  const cache = useQueryClient();
  const list = path + "/audits";
  const history = useQuery({
    queryKey: [list],
    queryFn: () => api<HistoryItem[]>(list),
  });
  const id = chosen || history.data?.[0]?.id;
  const item = list + "/" + id;
  const score = useQuery({
    queryKey: [item],
    enabled: !!id,
    queryFn: () => api<Score>(item),
  });
  const audit = useMutation({
    mutationFn: () => api<Score>(list, { max_pages: maxPages }),
    onSuccess: async (r) => {
      cache.setQueryData([list + "/" + r.audit_id], r);
      choose(r.audit_id);
      go(0);
      await cache.invalidateQueries({ queryKey: [list] });
    },
  });
  const analyst = sites.role !== "viewer";
  return (
    <>
      <div className="heading">
        <div>
          <h1 id="audit" tabIndex={-1}>
            {displayName || domain}
          </h1>
          <p>
            {displayName ? domain + " · " : ""}
            {score.data
              ? "Audited " +
                date(score.data.analyzed_at) +
                " · " +
                score.data.adapter +
                " / " +
                score.data.data_mode
              : "Website intelligence"}
          </p>
        </div>
        <div className="flex gap-2 flex-wrap items-center">
          {manage && (
            <>
              <button
                type="button"
                className="secondary"
                aria-label="Edit selected website"
                onClick={onEditSite}
              >
                <Pencil /> Edit
              </button>
              <button
                type="button"
                className="secondary danger"
                aria-label="Remove selected website"
                onClick={onDeleteSite}
              >
                <Trash2 /> Remove
              </button>
            </>
          )}
          {history.data && history.data.length > 1 && (
            <select
              aria-label="Audit date"
              value={id}
              onChange={(e) => choose(e.target.value)}
            >
              {history.data.map((h) => (
                <option key={h.id} value={h.id}>
                  {date(h.observed_at)}
                </option>
              ))}
            </select>
          )}
          {analyst && (
            <div className="flex gap-2 items-center">
              {sites.audit_mode === "real" && (
                <select
                  aria-label="Crawl pages"
                  value={maxPages}
                  disabled={audit.isPending}
                  onChange={(e) => setMaxPages(Number(e.target.value))}
                >
                  <option value={1}>1 page</option>
                  <option value={2}>2 pages</option>
                  <option value={3}>3 pages</option>
                </select>
              )}
              <button
                className="primary"
                disabled={audit.isPending}
                onClick={() => audit.mutate()}
              >
                {audit.isPending ? (
                  <LoaderCircle className="animate-spin" />
                ) : (
                  <ScanLine />
                )}
                {audit.isPending
                  ? "Auditing…"
                  : sites.audit_mode === "real"
                    ? "Run audit"
                    : "Run mock audit"}
              </button>
            </div>
          )}
        </div>
      </div>
      <Workflow path={path} id={score.data?.audit_id} tab={tab} go={go} />
      {audit.isPending && <Busy />}
      {audit.isSuccess && audit.data.audit_id === id && (
        <Note>Audit saved in test storage.</Note>
      )}
      {audit.error && <Note error>{audit.error.message}</Note>}
      <div id="panel" tabIndex={-1} />{" "}
      {history.error ? (
        <Note error>{history.error.message}</Note>
      ) : history.isLoading ? (
        <Busy />
      ) : tab === 2 ? (
        <Executions
          sitePath={path}
          role={sites.role}
          manage={["admin", "owner"].includes(sites.role)}
        />
      ) : tab === 3 ? (
        <Timeline
          path={path}
          items={history.data || []}
          select={(k) => {
            choose(k);
            go(0);
          }}
        />
      ) : !id ? (
        <Note>
          {analyst
            ? "No snapshots yet. Run an audit to see scores and issues."
            : "No snapshots yet. Ask an analyst to run an audit."}
        </Note>
      ) : score.error ? (
        <Note error>{score.error.message}</Note>
      ) : !score.data ? (
        <Busy />
      ) : tab === 1 ? (
        <Recommendations
          key={item}
          sitePath={path}
          path={item}
          score={score.data}
          analyst={analyst}
          manage={["admin", "owner"].includes(sites.role)}
          mode={sites.preview_mode}
        />
      ) : (
        <Overview score={score.data} next={() => go(1)} />
      )}
    </>
  );
}

function App() {
  const demo = useQuery({
    queryKey: ["demo-session"],
    queryFn: () => ensureDemoSession(),
    retry: false,
  });
  if (demo.isPending)
    return (
      <main className="page">
        <Brand />
        <div className="mt-6">
          <Busy />
        </div>
      </main>
    );
  if (demo.error || !demo.data)
    return (
      <main className="page">
        <Brand />
        <Note error>
          {(demo.error as Error | null)?.message ||
            "Restricted demo session could not start."}{" "}
          <button onClick={() => demo.refetch()}>Retry</button>
        </Note>
      </main>
    );
  return <Shell demo={demo.data} />;
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    {location.pathname.replace(/\/$/, "") === "/comparison" ? (
      <main className="publicLab">
        <nav aria-label="Public navigation">
          <Brand />
          <a href="/">Return to RankMemory</a>
        </nav>
        <Lab />
      </main>
    ) : (
      <App />
    )}
  </QueryClientProvider>,
);

function openModal(el: HTMLDialogElement | null) {
  if (!el) return;
  const opener = document.activeElement;
  el.showModal();
  el.querySelector("input")?.focus();
  return () => {
    el.close();
    if (opener instanceof HTMLElement) opener.focus();
  };
}
