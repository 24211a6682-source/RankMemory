import { BlurText } from "./effects";
import { Workflow } from "./workflow";
import { useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import type { Session } from "@supabase/supabase-js";
import {
  Layers3,
  ArrowRight,
  LayoutDashboard,
  BrainCircuit,
  FlaskConical,
  Lightbulb,
  LogOut,
  Plus,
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
  auth,
  api,
  date,
  local,
  type Space,
  type Sites,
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
function Login() {
  const [signup, setSignup] = useState(false);
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!auth) return;
    const data = new FormData(e.currentTarget);
    const credentials = {
      email: String(data.get("email")).trim(),
      password: String(data.get("password")),
    };
    setBusy(true);
    setInfo("");
    try {
      const result = signup
        ? await auth.signUp(credentials)
        : await auth.signInWithPassword(credentials);
      if (result.error) setInfo(result.error.message);
      else if (!result.data.session)
        setInfo("Check your email to confirm your account.");
    } catch {
      setInfo("Unable to reach authentication service.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login">
      <section className="intro">
        <Brand />
        <div>
          <span className="eyebrow">Website intelligence</span>
          <h1>
            <BlurText text="Give every audit" />
            <br />a <em>memory.</em>
          </h1>
          <p>
            Find SEO issues, then use past experiments to decide which fixes
            deserve another test.
          </p>
          <ol className="loop">
            <li>Audit a page and review the evidence.</li>
            <li>Approve a change in an isolated sandbox.</li>
            <li>
              Recall synthetic outcomes with Hindsight before the next decision.
            </li>
          </ol>
          <a className="labLink" href="/comparison">
            <FlaskConical /> Explore Comparison Lab <ArrowRight />
          </a>
          <small>Recorded examples · No account required</small>
        </div>
        <svg viewBox="0 0 620 310" aria-hidden="true">
          {Array.from({ length: 20 }, (_, i) => (
            <path
              key={i}
              fill="none"
              stroke="currentColor"
              opacity={0.95 - i * 0.038}
              d={`M-10 ${275 - i * 5} C160 ${310 - i * 15},270 ${-100 + i * 20},415 ${100 + i * 6} S550 ${180 - i * 8},650 ${-25 + i * 13}`}
            />
          ))}
        </svg>
      </section>
      <section className="entry">
        <form onSubmit={submit}>
          <h2>{signup ? "Create your account" : "Welcome back"}</h2>
          <p>
            {signup ? "Start a new workspace." : "Sign in to your workspace."}
          </p>
          {local && (
            <Note>Local verification · disposable credentials only</Note>
          )}
          {!auth && (
            <Note error>
              Supabase URL or publishable key missing. Configure the frontend
              environment.
            </Note>
          )}
          <label>
            Email address
            <input
              name="email"
              type="email"
              required
              autoComplete="email"
              placeholder="you@company.com"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              required
              type="password"
              aria-describedby={signup ? "password-guide" : undefined}
              minLength={signup ? 8 : 1}
              autoComplete={signup ? "new-password" : "current-password"}
              placeholder="Enter your password"
            />
          </label>
          {signup && (
            <small id="password-guide">
              Use at least 8 characters and a unique password. Confirm your
              email before signing in.
            </small>
          )}
          {info && <Note>{info}</Note>}
          <button className="primary w-full" disabled={!auth || busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}{" "}
            <ArrowRight />
          </button>
          <button
            type="button"
            className="link w-full mt-4"
            onClick={() => {
              setSignup(!signup);
              setInfo("");
            }}
          >
            {signup ? "Already registered? Sign in" : "Create an account"}
          </button>
        </form>
      </section>
    </main>
  );
}

const nav = [
  ["Overview", LayoutDashboard],
  ["Recommendations", Lightbulb],
  ["Executions", PlayCircle],
  ["Memory timeline", BrainCircuit],
  ["Comparison lab", FlaskConical],
] as const;

function Shell({ session }: { session: Session }) {
  const cache = useQueryClient();
  const [tab, setTab] = useState(0),
    [open, toggle] = useState(false);
  const [ws, setWs] = useState(""),
    [site, setSite] = useState(""),
    [dialog, setDialog] = useState("");
  const spaces = useQuery({
    queryKey: [base],
    queryFn: () => api<Space[]>(base),
  });
  const workspace = spaces.data?.find((s) => s.id === ws) || spaces.data?.[0];
  const sitesPath = base + "/" + workspace?.id + "/websites";
  const sites = useQuery({
    queryKey: [sitesPath],
    enabled: !!workspace,
    queryFn: () => api<Sites>(sitesPath),
  });
  const website =
    sites.data?.sites.find((s) => s.id === site) || sites.data?.sites[0];
  const manage = ["admin", "owner"].includes(sites.data?.role || "");
  const [saved, setSaved] = useState("");
  const create = useMutation({
    mutationFn: async (value: string) => {
      if (dialog === "workspace")
        return api<{ id: string }>(base, { name: value });
      const url = new URL(value.includes("://") ? value : "https://" + value);
      if (
        url.protocol !== "https:" ||
        url.username ||
        url.password ||
        url.port
      )
        throw Error("Enter only a public HTTPS domain.");
      return api<{ id: string }>(sitesPath, { url: url.origin });
    },
    onSuccess: async ({ id }) => {
      const space = dialog === "workspace";
      await cache.invalidateQueries({ queryKey: [space ? base : sitesPath] });
      if (space) {
        setWs(id);
        setSite("");
      } else setSite(id);
      setSaved(space ? "Workspace created." : "Website registered.");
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
  function modal(name: string) {
    create.reset();
    setDialog(name);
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
          <button aria-label="New workspace" onClick={() => modal("workspace")}>
            <Plus />
          </button>
        </div>
        <div className="eyebrow">Workspace</div>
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
          {manage && (
            <button aria-label="Add website" onClick={() => modal("website")}>
              <Plus />
            </button>
          )}
        </div>
        <div className="siteList">
          {sites.data?.sites.map((s) => (
            <button
              key={s.id}
              className={website === s ? "selected" : ""}
              onClick={() => {
                setSite(s.id);
                setTab(0);
                toggle(false);
              }}
            >
              <Globe2 />
              <span className="truncate">{s.domain}</span>
            </button>
          ))}
        </div>
        <div className="account">
          <span className="avatar">
            {session.user.email?.[0].toUpperCase()}
          </span>
          <div className="min-w-0">
            <div className="truncate">{session.user.email}</div>
            <small>{sites.data?.role || "Account"}</small>
          </div>
          <button
            aria-label="Sign out"
            onClick={() => auth?.signOut({ scope: "local" })}
          >
            <LogOut />
          </button>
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
              <span className="truncate hidden sm:inline">{website.domain}</span>
            </>
          )}
          <ChevronRight />
          <strong>{nav[tab][0]}</strong>
          <span className="badge ml-auto">
            <ShieldCheck />
            {local ? "Local test" : "Test workspace"}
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
                  ? "Register a public HTTPS origin to begin."
                  : "Group your sites and audit history in one place."}
              </p>
              {!workspace || manage ? (
                <button
                  className="primary"
                  onClick={() => modal(workspace ? "website" : "workspace")}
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
              tab={tab}
              sites={sites.data!}
              go={setTab}
            />
          )}
        </div>
      </main>
      {dialog && (
        <dialog
          className="overlay"
          aria-label={"New " + dialog}
          ref={openModal}
          onCancel={(event) => {
            event.preventDefault();
            if (!create.isPending) setDialog("");
          }}
        >
          <form
            className="card modal"

            aria-label={"New " + dialog}
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate(
                String(new FormData(e.currentTarget).get("value")).trim(),
              );
            }}
          >
            <div className="flex justify-between">
              <h2>
                {dialog === "workspace" ? "Create workspace" : "Add website"}
              </h2>
              <button
                type="button"
                aria-label="Close"
                disabled={create.isPending}
                onClick={() => setDialog("")}
              >
                <X />
              </button>
            </div>
            <label>
              {dialog === "workspace" ? "Workspace name" : "Website URL"}
              <input
                autoFocus
                name="value"
                placeholder={
                  dialog === "workspace" ? "Team name" : "https://example.com"
                }
                maxLength={dialog === "workspace" ? 120 : 300}
                required
              />
            </label>
            {dialog === "website" && (
              <p>
                Registration uses the public HTTPS hostname from your URL. Crawls respect robots.txt and website access restrictions.
              </p>
            )}
            {create.error && <Note error>{create.error.message}</Note>}
            <button className="primary mt-5" disabled={create.isPending}>
              {create.isPending ? "Saving…" : "Save " + dialog}
              <ArrowRight />
            </button>
          </form>
        </dialog>
      )}
    </div>
  );
}

function Site({
  path,
  domain,
  tab,
  sites,
  go,
}: {
  path: string;
  domain: string;
  tab: number;
  sites: Sites;
  go: (n: number) => void;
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
            {domain}
          </h1>
          <p>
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
  const [session, set] = useState<Session | null | undefined>(
    auth ? undefined : null,
  );
  useEffect(() => {
    let current: string | undefined;
    const sub = auth?.onAuthStateChange((_event, s) => {
      if (s?.user.id !== current) client.clear();
      current = s?.user.id;
      set(s);
    });
    return () => sub?.data.subscription.unsubscribe();
  }, []);
  if (session === undefined) return <Busy />;
  return session ? (
    <Shell key={session.user.id} session={session} />
  ) : (
    <Login />
  );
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
