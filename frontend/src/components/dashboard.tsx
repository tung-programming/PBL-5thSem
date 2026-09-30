"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Background, Controls, MiniMap, ReactFlow } from "@xyflow/react";
import type { Edge, Node } from "@xyflow/react";
import { api, Graph, Project, User } from "../lib/api";

type Issue = { alert_id?: string; recommendation_id?: string; incident_id?: string; vulnerability_id?: string; title?: string; package_name?: string; severity?: string; status?: string; description?: string; recommendation?: string; reason?: string; vulnerability?: { title?: string; cve_id?: string } };
type Scan = { scan_id: string; status?: string; timestamp?: string; dependency_count?: number };
type ExtractedPackage = { name: string; normalized_name: string; version: string; ecosystem: string; confidence: number };
type Notification = { notification_id: string; alert_id: string; title: string; body: string; created_at: string; read_at?: string | null };
type View = "overview" | "dependencies" | "vulnerabilities" | "alerts" | "recommendations" | "incidents" | "scans";
const views: { id: View; label: string; icon: string }[] = [
  { id: "overview", label: "Overview", icon: "◫" }, { id: "dependencies", label: "Dependency graph", icon: "⌘" },
  { id: "vulnerabilities", label: "Vulnerabilities", icon: "⚑" }, { id: "alerts", label: "Alerts", icon: "◉" },
  { id: "recommendations", label: "Recommendations", icon: "✳" }, { id: "incidents", label: "Incidents", icon: "⌁" }, { id: "scans", label: "Scan history", icon: "↻" },
];
const title = (s: string) => s.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());

export default function Dashboard() {
  const [token, setToken] = useState(""); const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]); const [project, setProject] = useState<Project | null>(null);
  const [adminMode, setAdminMode] = useState(false);
  const [view, setView] = useState<View>("overview"); const [modal, setModal] = useState(false); const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [data, setData] = useState<unknown>(null); const [loading, setLoading] = useState(false); const [error, setError] = useState(""); const [notice, setNotice] = useState("");
  const [nlpReview, setNlpReview] = useState<{ project: Project; packages: ExtractedPackage[] } | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]); const [notificationsOpen, setNotificationsOpen] = useState(false);

  const loadProjects = useCallback(async (auth: string) => {
    const result = await api<{ items?: Project[] } | Project[]>("/projects", auth);
    const items = Array.isArray(result) ? result : result.items ?? []; setProjects(items);
    setProject((current) => current ? items.find((p) => p.project_id === current.project_id) ?? current : current);
  }, []);

  const loadNotifications = useCallback(async (auth: string) => {
    try { const page = await api<{ items: Notification[] }>("/notifications?page_size=50", auth); setNotifications(page.items); }
    catch { setNotifications([]); }
  }, []);

  useEffect(() => {
    const saved = localStorage.getItem("archaeology_token"); if (!saved) return;
    setToken(saved); api<User>("/auth/me", saved).then(async (me) => { setUser(me); await Promise.all([loadProjects(saved), loadNotifications(saved)]); }).catch(() => { localStorage.removeItem("archaeology_token"); setToken(""); });
  }, [loadProjects, loadNotifications]);

  const loadProjectData = useCallback(async () => {
    if (!project || !token) return;
    const endpoint: Record<View, string> = { overview: `/projects/${project.project_id}`, dependencies: `/projects/${project.project_id}/dependency-graph`, vulnerabilities: `/projects/${project.project_id}/vulnerabilities`, alerts: `/projects/${project.project_id}/alerts`, recommendations: `/projects/${project.project_id}/recommendations`, incidents: `/projects/${project.project_id}/incidents`, scans: `/projects/${project.project_id}/scans` };
    setLoading(true); setError(""); setData(null);
    try {
      if (view === "overview") {
        const [projectResult, depsResult, alertsResult, scansResult, riskResult] = await Promise.allSettled([
          api<Record<string, unknown>>(endpoint[view], token), api<{ dependencies: unknown[] }>(`/projects/${project.project_id}/dependencies`, token),
          api<{ items: unknown[] }>(`/projects/${project.project_id}/alerts`, token), api<{ items: unknown[] }>(`/projects/${project.project_id}/scans`, token),
          api<Record<string, unknown>>(`/projects/${project.project_id}/risk-assessment`, token),
        ]);
        const failed = [projectResult, depsResult, alertsResult, scansResult, riskResult].filter((item) => item.status === "rejected").length;
        if (projectResult.status === "rejected") throw projectResult.reason;
        if (failed) setError(`${failed} overview request${failed === 1 ? "" : "s"} failed. Check that the API and databases are running, then refresh.`);
        setData({ project: projectResult.status === "fulfilled" ? projectResult.value : {}, dependencies: depsResult.status === "fulfilled" ? depsResult.value.dependencies.length : null, alerts: alertsResult.status === "fulfilled" ? alertsResult.value.items.length : null, scans: scansResult.status === "fulfilled" ? scansResult.value.items : [], risk: riskResult.status === "fulfilled" ? riskResult.value : null });
      } else setData(await api<unknown>(endpoint[view], token));
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load project data"); }
    finally { setLoading(false); }
  }, [project, token, view]);
  useEffect(() => { void loadProjectData(); }, [loadProjectData]);

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); const fd = new FormData(event.currentTarget);
    try {
      if (authMode === "register") await api<User>("/auth/register", undefined, { method: "POST", body: JSON.stringify({ name: fd.get("name"), email: fd.get("email"), password: fd.get("password") }) });
      const result = await api<{ access_token: string; user: User }>("/auth/login", undefined, { method: "POST", body: JSON.stringify({ email: fd.get("email"), password: fd.get("password") }) });
      localStorage.setItem("archaeology_token", result.access_token); setToken(result.access_token); setUser(result.user); await Promise.all([loadProjects(result.access_token), loadNotifications(result.access_token)]);
    } catch (e) { setError(e instanceof Error ? e.message : "Sign in failed"); }
  }
  function signOut() { localStorage.removeItem("archaeology_token"); setToken(""); setUser(null); setProject(null); setProjects([]); }
  async function markNotificationRead(item: Notification) { try { await api(`/notifications/${item.notification_id}`, token, { method: "PATCH", body: JSON.stringify({ is_read: !item.read_at }) }); await loadNotifications(token); } catch (e) { setError(e instanceof Error ? e.message : "Notification update failed"); } }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setNotice(""); const fd = new FormData(event.currentTarget);
    const name = String(fd.get("name") ?? ""); const description = String(fd.get("description") ?? ""); const source = String(fd.get("source_type") ?? "MANUAL");
    try {
      const created = await api<Project>("/projects", token, { method: "POST", body: JSON.stringify({ name, description, source_type: source === "GITHUB" ? "GITHUB" : "MANUAL" }) });
      if (source === "GITHUB") await api(`/github/projects/${created.project_id}/import`, token, { method: "POST", body: JSON.stringify({ repository_url: fd.get("repository_url"), branch: fd.get("branch") || "main", github_token: fd.get("github_token") || null }), signal: AbortSignal.timeout(120000) });
      if (source === "MANIFEST") await api(`/projects/${created.project_id}/ingest-manifest`, token, { method: "POST", body: JSON.stringify({ manifest_content: fd.get("manifest_content"), manifest_type: fd.get("manifest_type"), commit_hash: "manual-upload" }) });
      if (source === "MANUAL" && description.trim()) {
        const extracted = await api<{ extracted_packages: ExtractedPackage[] }>("/projects/nlp-extract", token, { method: "POST", body: JSON.stringify({ description_text: description }) });
        setProject(created); setView("overview"); setModal(false); await loadProjects(token);
        if (extracted.extracted_packages.length) setNlpReview({ project: created, packages: extracted.extracted_packages });
        else setNotice("Project created. No package/version pairs were detected; add dependencies through a manifest or update the description.");
        return;
      }
      setProject(created); setView("overview"); setModal(false); setNotice("Project created. Its latest analysis is loading."); await loadProjects(token);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create project"); }
  }

  async function confirmNlpPackages(packages: ExtractedPackage[]) {
    if (!nlpReview) return;
    setError("");
    try {
      await api(`/projects/${nlpReview.project.project_id}/nlp-confirm`, token, { method: "POST", body: JSON.stringify({ confirmed_packages: packages }) });
      setNlpReview(null); setNotice(`${packages.length} confirmed dependencies were saved and analyzed.`); await loadProjectData();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save confirmed dependencies"); }
  }

  if (!token || !user) return <AuthScreen mode={authMode} setMode={setAuthMode} onSubmit={authenticate} error={error} />;
  const alerts = (data as { items?: Issue[] } | null)?.items ?? [];
  const overview = data as { project?: Record<string, unknown>; dependencies?: number | null; alerts?: number | null; scans?: Scan[]; risk?: Record<string, unknown> | null } | null;
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark">D</span><span className="brand-text">Dependency<br/>Archaeology</span></div>
      <section><div className="nav-label">WORKSPACE</div><button className={`nav-item ${!project && !adminMode ? "active" : ""}`} onClick={() => { setAdminMode(false); setProject(null); setView("overview"); }}>◫ <span className="nav-copy">All projects</span></button>{user.role?.name === "ADMIN" && <button className={`nav-item ${adminMode ? "active" : ""}`} onClick={() => { setAdminMode(true); setProject(null); }}>▦ <span className="nav-copy">Admin console</span></button>}</section>
      {project && <section><div className="nav-label">PROJECT</div>{views.map((item) => <button key={item.id} className={`nav-item ${view === item.id ? "active" : ""}`} onClick={() => setView(item.id)}>{item.icon}<span className="nav-copy">{item.label}</span></button>)}</section>}
      <div className="side-bottom"><div className="nav-label">ACCOUNT</div><button className="nav-item" onClick={signOut}>↪ <span className="nav-copy">Sign out</span></button></div>
    </aside>
    <main className="main"><header className="topbar"><div className="crumb">Workspace {adminMode ? " / Admin console" : project && <> / {project.name} / {title(view)}</>}</div><div className="row" style={{ position: "relative" }}><button className="btn" aria-label="Notifications" onClick={() => { const opening = !notificationsOpen; setNotificationsOpen(opening); if (opening) void loadNotifications(token); }}>♧ {notifications.filter((item) => !item.read_at).length > 0 && <span className="badge">{notifications.filter((item) => !item.read_at).length}</span>}</button><span className="subtle">{user.name || user.email}</span><div className="avatar">{(user.name || user.email)[0]?.toUpperCase()}</div>{notificationsOpen && <div className="panel" style={{ position: "absolute", zIndex: 4, right: 0, top: 45, width: 360, maxHeight: 440, overflow: "auto", boxShadow: "0 15px 40px #14211b22" }}><div className="row"><h2 className="panel-title">Notifications</h2><button className="btn" onClick={() => setNotificationsOpen(false)}>Close</button></div>{notifications.length ? notifications.map((item) => <button key={item.notification_id} onClick={() => void markNotificationRead(item)} style={{ width: "100%", textAlign: "left", padding: 12, border: 0, borderBottom: "1px solid var(--line)", background: item.read_at ? "white" : "#f1f7f2" }}><strong style={{ fontSize: 12 }}>{item.title}</strong><div className="subtle">{item.body}</div><div className="project-meta">{new Date(item.created_at).toLocaleString()} · {item.read_at ? "Read" : "Unread"}</div></button>) : <div className="empty">No notifications yet.</div>}</div>}</div></header>
      <div className="content">
        {adminMode ? <AdminPanel token={token}/> : !project ? <><div className="row"><div><div className="eyebrow">SOFTWARE SUPPLY CHAIN</div><h1 className="heading">Your projects</h1><div className="subtle">Understand what your software depends on and where risk is hiding.</div></div><button className="btn primary" onClick={() => { setError(""); setModal(true); }}>＋ Add project</button></div>
          <div className="cards"><Stat label="Projects monitored" value={projects.length} note="Across your workspace"/><Stat label="Dependencies" value="—" note="Select a project to inspect"/><Stat label="Open alerts" value="—" note="Risk findings across projects"/><Stat label="Last scan" value="—" note="Analysis activity"/></div>
          <div className="panel"><div className="row"><div><h2 className="panel-title">Projects</h2><div className="subtle">Repositories and manifests you are tracking</div></div><span className="badge">{projects.length} total</span></div>
            {projects.length ? <div className="project-list">{projects.map((p) => <button className="project-row" key={p.project_id} onClick={() => { setProject(p); setView("overview"); }} style={{ width: "100%", textAlign: "left", background: "white" }}><div><div className="project-name">{p.name}</div><div className="project-meta">{p.description || "No description"} · Added {p.created_at ? new Date(p.created_at).toLocaleDateString() : "recently"}</div></div><span className="badge"><span className="dot"/>{title(p.source_type || "project")}</span></button>)}</div> : <div className="empty">No projects yet. Add a GitHub repository or upload a dependency manifest to begin.</div>}
          </div></> : <>
          <div className="row"><div><div className="eyebrow">PROJECT WORKSPACE</div><h1 className="heading">{project.name}</h1><div className="subtle">{project.description || "Dependency intelligence and risk overview"}</div></div><div className="actions"><button className="btn" onClick={() => { setProject(null); setData(null); }}>← Projects</button><button className="btn" onClick={() => void loadProjectData()}>↻ Refresh</button></div></div>
          <div className="tabs">{views.map((item) => <button className={`tab ${view === item.id ? "active" : ""}`} key={item.id} onClick={() => setView(item.id)}>{item.label}</button>)}</div>
          {notice && <div className="success" style={{ margin: "15px 0" }}>{notice}</div>}{error && <div className="error" style={{ margin: "15px 0" }}>{error}</div>}
          {loading ? <div className="panel empty">Loading {title(view).toLowerCase()}…</div> : view === "overview" ? <><div className="cards"><Stat label="Dependencies" value={overview?.dependencies ?? "—"} note="Packages in this project"/><Stat label="Vulnerabilities" value={overview?.project?.vulnerability_count as number ?? "—"} note="Known package advisories"/><Stat label="Risk score" value={(overview?.risk?.risk_score as number | undefined) ?? "—"} note="Current project assessment"/><Stat label="Open alerts" value={overview?.alerts ?? "—"} note="Alerts in this project"/></div><div className="panel"><div className="row"><div><h2 className="panel-title">Project status</h2><p className="subtle">Explore dependencies, scan history, vulnerabilities, alerts, and remediation recommendations.</p></div><span className="badge">{overview?.scans?.length ?? 0} scans</span></div><div className="actions">{views.slice(1, 4).map((x) => <button key={x.id} className="btn" onClick={() => setView(x.id)}>{x.label} →</button>)}</div></div></> : view === "dependencies" ? <GraphPanel graph={data as Graph | null}/> : <DataPanel view={view} rows={alerts} token={token} projectId={project.project_id} isAdmin={user.role?.name === "ADMIN"} refresh={loadProjectData}/>}
        </>}
      </div>
    </main>
    {modal && <ProjectModal token={token} onClose={() => setModal(false)} onSubmit={createProject} error={error}/>}
    {nlpReview && <NlpReviewModal packages={nlpReview.packages} onCancel={() => setNlpReview(null)} onConfirm={confirmNlpPackages} error={error}/>}
  </div>;
}

function Stat({ label, value, note }: { label: string; value: string | number; note: string }) { return <div className="card stat"><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-note">{note}</div></div>; }

function AdminPanel({ token }: { token: string }) {
  type Tab = "analytics" | "users" | "projects" | "packages" | "vulnerabilities" | "alerts" | "recommendations" | "incidents" | "sync" | "audit";
  const tabs: { id: Tab; label: string }[] = [{ id: "analytics", label: "Analytics" }, { id: "users", label: "Users" }, { id: "projects", label: "Projects" }, { id: "packages", label: "Packages" }, { id: "vulnerabilities", label: "Vulnerabilities" }, { id: "alerts", label: "Alerts" }, { id: "recommendations", label: "Recommendations" }, { id: "incidents", label: "Incidents" }, { id: "sync", label: "Sync jobs" }, { id: "audit", label: "Audit logs" }];
  const [tab, setTab] = useState<Tab>("analytics");
  const [analytics, setAnalytics] = useState<Record<string, number> | null>(null);
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [busy, setBusy] = useState(false); const [error, setError] = useState(""); const [message, setMessage] = useState("");
  const endpoint: Record<Exclude<Tab, "analytics">, string> = { users: "/admin/users", projects: "/admin/projects", packages: "/admin/packages", vulnerabilities: "/admin/vulnerabilities", alerts: "/admin/alerts", recommendations: "/admin/recommendations", incidents: "/admin/incidents", sync: "/admin/sync-jobs", audit: "/admin/audit-logs" };
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const result = await api<Record<string, unknown>>(tab === "analytics" ? "/admin/analytics" : endpoint[tab], token);
      if (tab === "analytics") setAnalytics(result as Record<string, number>);
      else setRows((result.items as Array<Record<string, unknown>>) ?? []);
    } catch (e) { setError(e instanceof Error ? e.message : "Admin data could not be loaded"); }
    finally { setBusy(false); }
  }, [tab, token]);
  useEffect(() => { void load(); }, [load]);
  async function syncNow() {
    setBusy(true); setError(""); setMessage("Vulnerability synchronization is running…");
    try { const job = await api<Record<string, unknown>>("/admin/sync", token, { method: "POST", body: "{}", signal: AbortSignal.timeout(10 * 60 * 1000) }); setMessage(`Sync ${String(job.status).toLowerCase()}: ${job.records_processed ?? 0} advisories processed.`); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Sync could not be started"); }
    finally { setBusy(false); }
  }
  return <><div className="row"><div><div className="eyebrow">PLATFORM OPERATIONS</div><h1 className="heading">Admin console</h1><div className="subtle">Monitor platform data and vulnerability synchronization.</div></div><div className="actions"><button className="btn" onClick={() => void load()}>↻ Refresh</button><button className="btn primary" disabled={busy} onClick={() => void syncNow()}>Run vulnerability sync</button></div></div>
    <div className="tabs">{tabs.map((item) => <button key={item.id} className={`tab ${tab === item.id ? "active" : ""}`} onClick={() => setTab(item.id)}>{item.label}</button>)}</div>
    {message && <div className="success" style={{ margin: "15px 0" }}>{message}</div>}{error && <div className="error" style={{ margin: "15px 0" }}>{error}</div>}
    {tab === "analytics" ? analytics ? <div className="cards">{Object.entries(analytics).map(([key, value]) => <Stat key={key} label={title(key.replace(/_count$/, ""))} value={value} note="Current database total"/>)}</div> : <div className="panel empty">{busy ? "Loading analytics…" : "No analytics available."}</div> : <div className="panel"><div className="row"><div><h2 className="panel-title">{title(tab)}</h2><div className="subtle">First page of current records</div></div><span className="badge">{rows.length} records</span></div>{busy ? <div className="empty">Loading {tab}…</div> : rows.length ? <div className="project-list">{rows.map((row, i) => { const name = String(row.name ?? row.title ?? row.source_identifier ?? row.sync_job_id ?? row.project_id ?? row.user_id ?? row.package_id ?? `Record ${i + 1}`); const summary = [row.email, row.status, row.severity, row.source, row.records_processed != null ? `${row.records_processed} processed` : null, row.error_summary].filter(Boolean).join(" · "); return <div className="project-row" key={String(row.sync_job_id ?? row.user_id ?? row.project_id ?? row.package_id ?? row.vulnerability_id ?? i)}><div><div className="project-name">{name}</div><div className="project-meta">{summary || JSON.stringify(row).slice(0, 180)}</div></div>{row.status != null && <span className="badge">{title(String(row.status))}</span>}</div>; })}</div> : <div className="empty">No records have been returned for this section.</div>}</div>}
  </>;
}

function AuthScreen({ mode, setMode, onSubmit, error }: { mode: "login" | "register"; setMode: (m: "login" | "register") => void; onSubmit: (e: FormEvent<HTMLFormElement>) => void; error: string }) {
  return <div className="auth-wrap"><section className="auth-art"><div className="brand" style={{ padding: 0 }}><span className="brand-mark" style={{ background: "#ffffff22" }}>D</span> Dependency Archaeology</div><h1 className="heading" style={{ fontSize: 44, maxWidth: 480, lineHeight: 1.12, marginTop: 55 }}>Know what your software depends on.</h1><p style={{ color: "#c7d8ce", maxWidth: 400, lineHeight: 1.7 }}>Map dependency trees, surface vulnerabilities, and turn supply-chain risk into clear next steps.</p><div style={{ marginTop: 35, color: "#a9c8b6", fontSize: 12 }}>DEPENDENCY INTELLIGENCE · BUILT FOR DEVELOPERS</div></section><section className="auth-form"><form className="auth-box form-grid" onSubmit={onSubmit}><div className="eyebrow">WELCOME {mode === "login" ? "BACK" : "ABOARD"}</div><h1 className="heading">{mode === "login" ? "Sign in" : "Create account"}</h1><p className="subtle">{mode === "login" ? "Continue to your project workspace." : "Start tracking the dependencies that power your projects."}</p>{mode === "register" && <div className="field"><label>Name</label><input name="name" autoComplete="name" required/></div>}<div className="field"><label>Email</label><input name="email" type="email" autoComplete="email" required/></div><div className="field"><label>Password</label><input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={mode === "register" ? 12 : 1}/></div>{error && <div className="error">{error}</div>}<button className="btn primary" type="submit">{mode === "login" ? "Sign in" : "Create account"}</button><div className="subtle">{mode === "login" ? "New here?" : "Already registered?"} <button className="btn" type="button" style={{ padding: "4px 7px", border: 0, color: "var(--green)" }} onClick={() => setMode(mode === "login" ? "register" : "login")}>{mode === "login" ? "Create an account" : "Sign in"}</button></div></form></section></div>;
}

function ProjectModal({ onClose, onSubmit, token, error }: { onClose: () => void; onSubmit: (e: FormEvent<HTMLFormElement>) => void; token: string; error: string }) {
  const [source, setSource] = useState("GITHUB");
  const [githubToken, setGithubToken] = useState(""); const [repositoryUrl, setRepositoryUrl] = useState(""); const [branches, setBranches] = useState<string[]>([]); const [repositories, setRepositories] = useState<Array<{ full_name: string; html_url: string; default_branch: string; description?: string }>>([]); const [browseError, setBrowseError] = useState(""); const [browsing, setBrowsing] = useState(false);
  async function browseRepositories() { setBrowsing(true); setBrowseError(""); try { const result = await api<{ items: typeof repositories }>("/github/repositories", token, { method: "POST", body: JSON.stringify({ github_token: githubToken }) }); setRepositories(result.items); } catch (e) { setBrowseError(e instanceof Error ? e.message : "Could not list repositories"); } finally { setBrowsing(false); } }
  async function selectRepository(url: string) { setRepositoryUrl(url); const chosen = repositories.find((item) => item.html_url === url); setBranches(chosen?.default_branch ? [chosen.default_branch] : []); try { const result = await api<{ items: Array<{ name: string }> }>("/github/branches", token, { method: "POST", body: JSON.stringify({ repository_url: url, github_token: githubToken || null }) }); setBranches(result.items.map((item) => item.name)); } catch (e) { setBrowseError(e instanceof Error ? e.message : "Could not load repository branches"); } }
  return <div className="overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}><form className="modal form-grid" onSubmit={onSubmit}><div className="row"><div><div className="eyebrow">NEW WORKSPACE</div><h2 className="heading" style={{ fontSize: 23 }}>Add a project</h2></div><button type="button" className="btn" onClick={onClose}>✕</button></div><div className="field"><label>Project name</label><input name="name" placeholder="e.g. payments-api" required/></div>{source !== "MANUAL" && <div className="field"><label>Description</label><input name="description" placeholder="What does this project do?"/></div>}<div className="field"><label>Source</label><select name="source_type" value={source} onChange={(e) => setSource(e.target.value)}><option value="GITHUB">GitHub repository</option><option value="MANIFEST">Dependency manifest</option><option value="MANUAL">Manual / description</option></select></div>{source === "GITHUB" && <><div className="field"><label>GitHub token <span className="subtle">(needed to list private repositories)</span></label><div className="actions"><input name="github_token" type="password" autoComplete="off" value={githubToken} onChange={(e) => setGithubToken(e.target.value)} placeholder="Fine-grained token with repository read access"/><button type="button" className="btn" disabled={!githubToken || browsing} onClick={() => void browseRepositories()}>{browsing ? "Loading…" : "List repositories"}</button></div></div>{repositories.length > 0 && <div className="field"><label>Your repositories</label><select value={repositoryUrl} onChange={(e) => void selectRepository(e.target.value)}><option value="">Choose a repository</option>{repositories.map((repo) => <option value={repo.html_url} key={repo.html_url}>{repo.full_name}{repo.description ? ` · ${repo.description}` : ""}</option>)}</select></div>}<div className="field"><label>Repository URL</label><input name="repository_url" type="url" value={repositoryUrl} onChange={(e) => setRepositoryUrl(e.target.value)} placeholder="https://github.com/org/repository" required/></div><div className="field"><label>Branch</label>{branches.length ? <select key={branches.join("|")} name="branch" defaultValue={branches[0]}>{branches.map((branch) => <option key={branch}>{branch}</option>)}</select> : <input name="branch" defaultValue="main"/>}</div></>}{source === "MANIFEST" && <><div className="field"><label>Manifest format</label><select name="manifest_type"><option value="requirements.txt">requirements.txt</option><option value="Pipfile">Pipfile</option><option value="package.json">package.json</option><option value="pyproject.toml">pyproject.toml</option><option value="package-lock.json">package-lock.json</option><option value="npm-shrinkwrap.json">npm-shrinkwrap.json</option><option value="poetry.lock">poetry.lock</option></select></div><div className="field"><label>Manifest contents</label><textarea name="manifest_content" placeholder="Paste your dependency manifest…" required/></div></>}{source === "MANUAL" && <div className="field"><label>Describe the project and its packages</label><textarea name="description" placeholder="Example: FastAPI 0.115, Pydantic 2.9 and requests 2.32 power my API…" required/></div>}{browseError && <div className="error">{browseError}</div>}{error && <div className="error">{error}</div>}<div className="actions" style={{ justifyContent: "flex-end" }}><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn primary" type="submit">Create project</button></div></form></div>;
}

function NlpReviewModal({ packages, onCancel, onConfirm, error }: { packages: ExtractedPackage[]; onCancel: () => void; onConfirm: (items: ExtractedPackage[]) => Promise<void>; error: string }) {
  const [selected, setSelected] = useState(() => new Set(packages.map((_, i) => i)));
  const toggle = (index: number) => setSelected((current) => { const next = new Set(current); next.has(index) ? next.delete(index) : next.add(index); return next; });
  return <div className="overlay"><div className="modal form-grid"><div><div className="eyebrow">NLP SUGGESTIONS</div><h2 className="heading" style={{ fontSize: 23 }}>Review detected packages</h2><p className="subtle">Choose which suggestions to add. Nothing is stored until you confirm.</p></div><div className="project-list">{packages.map((pkg, i) => <label className="project-row" key={`${pkg.ecosystem}-${pkg.normalized_name}`}><div style={{ display: "flex", alignItems: "center", gap: 12 }}><input type="checkbox" checked={selected.has(i)} onChange={() => toggle(i)}/><div><div className="project-name">{pkg.name} {pkg.version}</div><div className="project-meta">{pkg.ecosystem} · {Math.round(pkg.confidence * 100)}% confidence</div></div></div><span className="badge">{title(pkg.ecosystem)}</span></label>)}</div>{error && <div className="error">{error}</div>}<div className="actions" style={{ justifyContent: "flex-end" }}><button className="btn" onClick={onCancel}>Skip</button><button className="btn primary" disabled={!selected.size} onClick={() => void onConfirm(packages.filter((_, i) => selected.has(i)))}>Confirm {selected.size} packages</button></div></div></div>;
}

function GraphPanel({ graph }: { graph: Graph | null }) {
  const nodes: Node[] = useMemo(() => (graph?.nodes ?? []).map((n, i) => ({ id: String(n.id), position: { x: (i % 4) * 210 + 35, y: Math.floor(i / 4) * 115 + 35 }, data: { label: n.label }, style: { border: "1px solid #cbd9cf", borderRadius: 9, padding: 10, background: "#fff", color: "#244a35", width: 165 } })), [graph]);
  const edges: Edge[] = useMemo(() => (graph?.edges ?? []).map((e, i) => ({ id: `${e.source}-${e.target}-${i}`, source: String(e.source), target: String(e.target), animated: false, style: { stroke: "#83a892" } })), [graph]);
  if (!graph?.nodes?.length) return <div className="panel empty">No dependency graph is available yet. Import a repository or ingest a manifest to populate dependencies.</div>;
  return <div className="panel"><div className="row" style={{ marginBottom: 16 }}><div><h2 className="panel-title">Dependency graph</h2><div className="subtle">{nodes.length} packages · {edges.length} relationships</div></div><span className="badge">Interactive map</span></div><div className="graphbox"><ReactFlow nodes={nodes} edges={edges} fitView><Background color="#e3ebe5" gap={20}/><Controls/><MiniMap nodeColor="#8fbaa0"/></ReactFlow></div></div>;
}

function DataPanel({ view, rows, token, projectId, isAdmin, refresh }: { view: View; rows: Issue[]; token: string; projectId: string; isAdmin: boolean; refresh: () => Promise<void> }) {
  const [localError, setLocalError] = useState("");
  const [items, setItems] = useState<Issue[] | Scan[]>(rows);
  const [incidentForm, setIncidentForm] = useState(false);
  const [evidenceIncident, setEvidenceIncident] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<Array<{ evidence_id: string; evidence_type: string; metadata: Record<string, unknown>; created_at: string }>>([]);
  const [knownVulnerabilities, setKnownVulnerabilities] = useState<Array<{ vulnerability_id: string; title: string; cve_id?: string | null }>>([]);
  useEffect(() => { setItems(rows); }, [rows]);
  useEffect(() => { if (view === "incidents") api<{ items: typeof knownVulnerabilities }>(`/projects/${projectId}/vulnerabilities`, token).then((page) => setKnownVulnerabilities(page.items)).catch(() => setKnownVulnerabilities([])); }, [view, projectId, token]);
  const collection = items as Array<Issue | Scan>;
  const statusChoices = view === "alerts" ? ["open", "acknowledged", "resolved", "ignored"] : view === "recommendations" ? ["open", "accepted", "dismissed", "completed"] : isAdmin ? ["reported", "under_investigation", "confirmed", "mitigated", "resolved", "dismissed"] : ["reported", "resolved", "dismissed"];
  const patch = async (id: string, status: string) => {
    const resource = view === "alerts" ? "alerts" : view === "recommendations" ? "recommendations" : "incidents";
    try { await api(`/${resource}/${id}`, token, { method: "PATCH", body: JSON.stringify({ status: status.toUpperCase() }) }); await refresh(); }
    catch (e) { setLocalError(e instanceof Error ? e.message : "Update failed"); }
  };
  async function createIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = new FormData(event.currentTarget);
    try { await api(`/projects/${projectId}/incidents`, token, { method: "POST", body: JSON.stringify({ title: form.get("title"), description: form.get("description"), severity: form.get("severity"), vulnerability_id: form.get("vulnerability_id") || null }) }); setIncidentForm(false); await refresh(); }
    catch (e) { setLocalError(e instanceof Error ? e.message : "Could not report incident"); }
  }
  async function openEvidence(id: string) {
    setEvidenceIncident(id);
    try { const page = await api<{ items: typeof evidence }>(`/incidents/${id}/evidence`, token); setEvidence(page.items); }
    catch (e) { setLocalError(e instanceof Error ? e.message : "Could not load evidence"); }
  }
  async function addEvidence(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!evidenceIncident) return; const form = new FormData(event.currentTarget);
    try { await api(`/incidents/${evidenceIncident}/evidence`, token, { method: "POST", body: JSON.stringify({ evidence_type: form.get("evidence_type"), metadata: { reference: form.get("reference"), note: form.get("note") } }) }); event.currentTarget.reset(); await openEvidence(evidenceIncident); }
    catch (e) { setLocalError(e instanceof Error ? e.message : "Could not add evidence"); }
  }
  return <div className="panel"><div className="row"><div><h2 className="panel-title">{title(view)}</h2><div className="subtle">Live records returned by the project API</div></div><div className="actions"><span className="badge">{collection.length} records</span>{view === "incidents" && <button className="btn primary" onClick={() => setIncidentForm(true)}>＋ Report incident</button>}</div></div>{localError && <div className="error" style={{ marginTop: 14 }}>{localError}</div>}{collection.length ? <div className="project-list">{collection.map((row, i) => { const issue = row as Issue; const scan = row as Scan; const id = view === "alerts" ? issue.alert_id : view === "recommendations" ? issue.recommendation_id : view === "incidents" ? issue.incident_id : issue.vulnerability_id; const recordId = id || scan.scan_id || String(i); return <div className="project-row" key={`${recordId}-${i}`}><div><div className="project-name">{issue.title || issue.vulnerability?.title || issue.package_name || `Scan ${recordId.slice(0, 8)}`}</div><div className="project-meta">{issue.reason || issue.description || issue.vulnerability?.cve_id || (scan.timestamp ? new Date(scan.timestamp).toLocaleString() : "No additional details")}</div></div><div className="actions"><span className="badge">{title(issue.severity || issue.status || scan.status || "open")}</span>{view === "incidents" && <button className="btn" onClick={() => void openEvidence(recordId)}>Evidence</button>}{view !== "scans" && view !== "vulnerabilities" && <select aria-label="Update status" className="btn" value={(issue.status || statusChoices[0]).toLowerCase()} onChange={(e) => void patch(recordId, e.target.value)}>{statusChoices.map((choice) => <option key={choice} value={choice}>{title(choice)}</option>)}</select>}</div></div>; })}</div> : <div className="empty">Nothing to show yet. Run a project scan or ingest dependency data to populate this section.</div>}{incidentForm && <div className="overlay"><form className="modal form-grid" onSubmit={createIncident}><div><div className="eyebrow">INCIDENT REPORTING</div><h2 className="heading" style={{ fontSize: 22 }}>Report an incident</h2></div><div className="field"><label>Title</label><input name="title" required maxLength={500}/></div><div className="field"><label>What happened?</label><textarea name="description" required/></div><div className="field"><label>Severity</label><select name="severity"><option>MEDIUM</option><option>LOW</option><option>HIGH</option><option>CRITICAL</option><option>UNKNOWN</option></select></div><div className="field"><label>Related vulnerability</label><select name="vulnerability_id"><option value="">None</option>{knownVulnerabilities.map((item) => <option value={item.vulnerability_id} key={item.vulnerability_id}>{item.cve_id ? `${item.cve_id} · ` : ""}{item.title}</option>)}</select></div><div className="actions"><button type="button" className="btn" onClick={() => setIncidentForm(false)}>Cancel</button><button className="btn primary">Submit incident</button></div></form></div>}{evidenceIncident && <div className="overlay"><div className="modal form-grid"><div className="row"><div><div className="eyebrow">EVIDENCE</div><h2 className="heading" style={{ fontSize: 22 }}>Incident evidence</h2></div><button className="btn" onClick={() => setEvidenceIncident(null)}>✕</button></div>{evidence.map((entry) => <div className="project-row" key={entry.evidence_id}><div><div className="project-name">{title(entry.evidence_type)}</div><div className="project-meta">{String(entry.metadata.reference || entry.metadata.note || "Evidence record")}</div></div><span className="subtle">{new Date(entry.created_at).toLocaleString()}</span></div>)}<form className="form-grid" onSubmit={addEvidence}><div className="field"><label>Evidence type</label><select name="evidence_type"><option>URL</option><option>LOG</option><option>DESCRIPTION</option><option>SCREENSHOT</option><option>FILE</option><option>OTHER</option></select></div><div className="field"><label>Reference or location</label><input name="reference" placeholder="URL or evidence location"/></div><div className="field"><label>Note</label><input name="note" placeholder="What does this evidence show?"/></div><button className="btn primary">Add evidence</button></form></div></div>}</div>;
}
