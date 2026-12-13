import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers3,
  Inbox,
  BookOpen,
  FlaskConical,
  Plus,
  ArrowUpRight,
  ArrowLeft,
  Search,
  GitPullRequest,
  CircleCheck,
  CircleDot,
  ChevronRight,
  Menu,
  X,
  Activity,
  Network,
  LayoutDashboard,
} from "lucide-react";
import AccountAccessPage from "./AccountAccessPage";
import KnowledgeLibrary from "./KnowledgeLibrary";
import EvaluationResults from "./EvaluationResults";
import ScenarioLab from "./ScenarioLab";
import WorkflowQueue from "./WorkflowQueue";
import CaseConversation from "./CaseConversation";
import OperationsDashboard from "./OperationsDashboard";
import { request, demoToken, formatTime, money } from "./WorkspaceApi";
import "./WorkspaceStyles.css";

const examples = [
  [
    "Payment discrepancy",
    "The collection dashboard is showing incorrect numbers.",
  ],
  ["Product requirement", "We need AI to improve agent productivity."],
  [
    "Calling restriction",
    "The system is not allowing agents to call customers after 7 PM.",
  ],
  ["Failed correction", "Pune dashboard and finance disagree for 2026-12-10."],
];
function Workspace() {
  const [session, setSession] = useState(null),
    [role, setRole] = useState("Requester"),
    [secret, setSecret] = useState("");
  const [page, setPage] = useState("Dashboard"),
    [items, setItems] = useState([]),
    [item, setItem] = useState(null),
    [dashboardData, setDashboardData] = useState(null);
  const [query, setQuery] = useState(""),
    [filter, setFilter] = useState("All cases"),
    [modal, setModal] = useState(false),
    [mobile, setMobile] = useState(false);
  const [message, setMessage] = useState(""),
    [fail, setFail] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [articles, setArticles] = useState([]),
    [report, setReport] = useState(null),
    [day, setDay] = useState("2026-12-10"),
    [branch, setBranch] = useState("Pune");
  const token = session?.account ? "cookie" : session?.demo ? demoToken(role) : secret;
  async function logout() {
    await request("auth/signout", "", {});
    location.replace("/");
  }
  const refresh = () =>
    Promise.all([
      request("cases", token).then(setItems),
      request("dashboard", token).then(setDashboardData),
    ]);
  useEffect(() => {
    request("session", "")
      .then(setSession)
      .catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    if (token) refresh().catch((e) => setError(e.message));
  }, [token]);
  useEffect(() => {
    if (page === "Knowledge" && token)
      request("knowledge", token)
        .then(setArticles)
        .catch((e) => setError(e.message));
  }, [page, token]);
  useEffect(() => {
    if (page === "Sandbox" && token)
      request(
        "sandbox/collections?branch=" +
          encodeURIComponent(branch) +
          "&day=" +
          day,
        token,
      )
        .then(setReport)
        .catch((e) => setError(e.message));
  }, [page, branch, day, token]);
  async function run(fn) {
    if (busy) return false;
    setBusy(true);
    setError("");
    try {
      await fn();
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  const openCase = (id) =>
    run(async () => {
      setItem(await request("cases/" + id, token));
      setPage("Case details");
    });
  function navigate(name) {
    setPage(name);
    setMobile(false);
    setError("");
    if (token) refresh().catch((e) => setError(e.message));
  }
  function start(text = "", failure = false) {
    setMessage(text);
    setFail(failure);
    setModal(true);
    setMobile(false);
    setError("");
  }
  function update(endpoint, body) {
    return run(async () => {
      setItem(
        await request("cases/" + item.id + "/" + endpoint, token, {
          ...body,
          version: item.version,
        }),
      );
      await refresh();
    });
  }
  const reviewing = (i) =>
    ["Awaiting review", "Awaiting approval", "Conflict review"].includes(
      i.status,
    );
  const visible = items.filter(
    (i) =>
      (filter === "All cases" ||
        (filter === "In review" ? reviewing(i) : i.status === "Closed")) &&
      (i.title + " " + i.category).toLowerCase().includes(query.toLowerCase()),
  );
  const nav = [
    ["Dashboard", LayoutDashboard],
    ["Case inbox", Inbox],
    ["Workflow queue", Activity],
    ["Scenario lab", Layers3],
    ["Evaluations", CircleCheck],
    ["Knowledge", BookOpen],
    ["Sandbox", FlaskConical],
  ];
  if (!session) return <main className="access-page">{error || "Opening workspace…"}</main>;
  if (!session.demo && !token) return <AccountAccessPage session={session} onToken={setSecret} onAccount={account=>setSession({...session,account})}/>;
  return (
    <div className="shell">
      <aside className={"rail " + (mobile ? "opened" : "")}>
        <div className="brand">
          <span className="brand-icon">
            <Network size={23} />
          </span>
          Mira
          <button
            className="mobile-close"
            aria-label="Close navigation"
            onClick={() => setMobile(false)}
          >
            <X />
          </button>
        </div>
        <button className="rail-create" onClick={() => start()}>
          <Plus size={17} /> New case
        </button>
        <div className="rail-label">WORKSPACE</div>
        <nav>
          {nav.map(([name, Icon]) => (
            <button
              key={name}
              className={
                page === name ||
                (name === "Case inbox" && page === "Case details")
                  ? "active"
                  : ""
              }
              onClick={() => navigate(name)}
            >
              <Icon size={18} />
              {name}
            </button>
          ))}
        </nav>
        <div className="rail-bottom">
          <div className="online">
            <i />
            {session?.interpreter || "Connecting"}
          </div>
          {session.account && <div>{session.account.name} · {session.account.role}</div>}
          {!session.demo && <button className="rail-signout" onClick={()=>run(logout)}>Sign out</button>}
          {session?.demo && !session.account && (
            <label>
              Demo role
              <select value={role} onChange={(e) => setRole(e.target.value)}>
                {session.roles.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </label>
          )}
        </div>
      </aside>
      <main>
        <header className="topbar">
          <button
            className="mobile-open"
            aria-label="Open navigation"
            onClick={() => setMobile(true)}
          >
            <Menu />
          </button>
          <Layers3 size={16} />
          Engineering workspace <ChevronRight size={13} /> <b>{page}</b>
        </header>
        <div className="content">
          {error && (
            <div className="error" role="alert">
              {error}
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                <X size={14} />
              </button>
            </div>
          )}
          {page === "Case details" && item ? (
            <>
              <button className="back" onClick={() => navigate("Case inbox")}>
                <ArrowLeft size={15} />
                Case inbox
              </button>
              <CaseConversation
                key={item.id}
                item={item}
                role={session?.account?.role || (session?.demo ? role : null)}
                busy={busy}
                openCase={openCase}
                send={(message) => update("messages", { message })}
                perform={(action, note) => update("actions", { action, note })}
              />
            </>
          ) : page === "Dashboard" ? (
            <OperationsDashboard
              data={dashboardData}
              busy={busy}
              onNavigate={navigate}
              onOpenCase={openCase}
              onIntake={(text) =>
                run(async () => {
                  const result = await request("cases", token, {
                    message: text,
                  });
                  setItem(result);
                  setPage("Case details");
                  await refresh();
                })
              }
            />
          ) : page === "Scenario lab" ? (
            <ScenarioLab busy={busy} launch={turns => run(async () => {
              let result = await request("cases", token, {message: turns[0]});
              setItem(result);
              for (const message of turns.slice(1)) {
                result = await request("cases/"+result.id+"/messages", token, {message,version:result.version});
                setItem(result);
              }
              setPage("Case details");
              await refresh();
            })}/>
          ) : page === "Evaluations" ? (
            <EvaluationResults token={token}/>
          ) : page === "Workflow queue" ? (
            <WorkflowQueue cases={items} openCase={openCase}/>
          ) : page === "Knowledge" ? (
            <KnowledgeLibrary articles={articles} role={session.account?.role || (session.demo ? role : null)} busy={busy} review={(article, data)=>run(async()=>{
              setArticles(await request("knowledge/"+article.id+"/reviews",token,{...data,review_id:article.review_id}));
            })}/>
          ) : page === "Sandbox" ? (
            <>
              <h1>Collection sandbox</h1>
              <p className="subtitle">
                Inspect the original dashboard alongside the settled-payment
                ledger.
              </p>
              <div className="card pad">
                <div className="filters">
                  <label>
                    Branch
                    <select
                      value={branch}
                      onChange={(e) => setBranch(e.target.value)}
                    >
                      <option>Pune</option>
                      <option>New York</option>
                    </select>
                  </label>
                  <label>
                    Business date
                    <input
                      type="date"
                      value={day}
                      onChange={(e) => setDay(e.target.value)}
                    />
                  </label>
                </div>
                {report && (
                  <>
                    <div className="totals">
                      <div>
                        Dashboard<strong>{money(report.dashboard)}</strong>
                      </div>
                      <div>
                        Finance<strong>{money(report.finance)}</strong>
                      </div>
                    </div>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            {[
                              "Payment",
                              "Amount",
                              "Dashboard date",
                              "Finance date",
                            ].map((x) => (
                              <th key={x}>{x}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {report.payments.map((p) => (
                            <tr key={p.id}>
                              <td>{p.id}</td>
                              <td>{money(p.amount)}</td>
                              <td>{p.dashboard_date}</td>
                              <td>{p.finance_date}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <button
                      className="outline"
                      onClick={() =>
                        start(
                          branch +
                            " dashboard and finance disagree for " +
                            day +
                            ".",
                        )
                      }
                    >
                      Investigate this comparison <ArrowUpRight size={15} />
                    </button>
                  </>
                )}
              </div>
            </>
          ) : (
            <>
              <div className="title-row">
                <div>
                  <h1>Case inbox</h1>
                  <p className="subtitle">
                    Investigations, product requests, and decisions in one
                    place.
                  </p>
                </div>
                <button className="primary" onClick={() => start()}>
                  <Plus size={16} />
                  New case
                </button>
              </div>
              <div className="stats">
                {[
                  [Inbox, "Total cases", items.length],
                  [GitPullRequest, "In review", items.filter(reviewing).length],
                  [
                    CircleCheck,
                    "Resolved",
                    items.filter((i) => i.status === "Closed").length,
                  ],
                ].map(([Icon, label, value]) => (
                  <div className="stat card" key={label}>
                    <span>
                      <Icon size={16} />
                      {label}
                    </span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>
              <section className="card register">
                <div className="register-tools">
                  <div className="tabs">
                    {["All cases", "In review", "Resolved"].map((f) => (
                      <button
                        key={f}
                        className={filter === f ? "selected" : ""}
                        onClick={() => setFilter(f)}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                  <label className="search">
                    <Search size={15} />
                    <input
                      aria-label="Search cases"
                      placeholder="Search cases"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </label>
                </div>
                {visible.length === 0 ? (
                  <div className="empty">
                    <span>
                      <Inbox size={28} />
                    </span>
                    <h3>
                      {items.length
                        ? "No matching cases"
                        : "Your case inbox is clear"}
                    </h3>
                    <p>
                      {items.length
                        ? "Try a different filter or search."
                        : "Open a case to investigate a problem or define a product request."}
                    </p>
                  </div>
                ) : (
                  visible.map((i) => (
                    <button
                      className="case-row"
                      key={i.id}
                      onClick={() => openCase(i.id)}
                    >
                      <CircleDot size={17} />
                      <div>
                        <strong>{i.title}</strong>
                        <small>
                          {i.category} · {formatTime(i.updated)}
                        </small>
                      </div>
                      <span className="pill">{i.status}</span>
                      <ChevronRight size={15} />
                    </button>
                  ))
                )}
              </section>
              <section className="examples">
                <h2>Try a sandbox case</h2>
                <div className="example-grid">
                  {examples.map(([label, text], i) => (
                    <button key={label} onClick={() => start(text, i === 3)}>
                      <span>{label}</span>
                      <ArrowUpRight size={16} />
                    </button>
                  ))}
                </div>
              </section>
            </>
          )}
        </div>
      </main>
      {modal && (
        <div className="overlay">
          <form
            role="dialog"
            aria-modal="true"
            aria-label="New case"
            className="dialog card"
            onSubmit={(e) => {
              e.preventDefault();
              run(async () => {
                const result = await request("cases", token, {
                  message,
                  failure_demo: fail,
                });
                setItem(result);
                setModal(false);
                setPage("Case details");
                await refresh();
              });
            }}
          >
            <div className="title-row">
              <h2>New case</h2>
              <button
                type="button"
                aria-label="Cancel"
                onClick={() => setModal(false)}
              >
                <X size={19} />
              </button>
            </div>
            <label>
              What’s happening?
              <textarea
                autoFocus
                required
                maxLength={4000}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Describe the problem or the outcome you need…"
              />
            </label>
            {fail && (
              <p className="muted">
                Sandbox experiment: test a Pune-only correction first.
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy || !message.trim()}>
              {busy ? "Investigating…" : "Open case"}
              <ArrowUpRight size={16} />
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<Workspace />);
