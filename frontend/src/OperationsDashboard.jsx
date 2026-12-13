import React, { useState } from "react";
import { FlaskConical, PlusCircle, ArrowRight } from "lucide-react";
import { formatTime } from "./WorkspaceApi";

export default function OperationsDashboard({
  data,
  busy,
  onIntake,
  onNavigate,
  onOpenCase,
}) {
  const [prompt, setPrompt] = useState("");
  const counts = data?.counts || {
    open_requests: 0,
    bugs: 0,
    feature_requests: 0,
    pending_approvals: 0,
    investigating_escalated: 0,
    resolved_issues: 0,
  };
  const telemetry = data?.telemetry || {
    agent_executions: 0,
    total_tokens: 0,
    estimated_cost_usd: 0,
    avg_latency_ms: 0,
    open_prd_conflicts: 0,
  };
  const activity = data?.recent_activity || [];

  async function submit(e) {
    e.preventDefault();
    const text = prompt.trim();
    if (!text || busy) return;
    const ok = await onIntake(text);
    if (ok) setPrompt("");
  }

  const kpis = [
    ["Open Requests", counts.open_requests, "kpi-neutral"],
    ["Bugs", counts.bugs, "kpi-red"],
    ["Feature Requests", counts.feature_requests, "kpi-indigo"],
    ["Pending Approvals", counts.pending_approvals, "kpi-amber"],
    ["Investigating / Escalated", counts.investigating_escalated, "kpi-blue"],
    ["Resolved Issues", counts.resolved_issues, "kpi-green"],
  ];

  return (
    <>
      <div className="title-row">
        <div>
          <h1>Engineering Operations Dashboard</h1>
          <p className="subtitle">
            Natural-language intake, autonomous investigation, PRD governance,
            and resolution tracking.
          </p>
        </div>
        <button
          className="dark-btn"
          onClick={() => onNavigate("Scenario lab")}
        >
          <FlaskConical size={16} />
          Open Scenario Lab
        </button>
      </div>

      <section className="card pad intake-card">
        <div className="eyeline">REPORT A PROBLEM OR REQUEST A CAPABILITY</div>
        <form className="intake-form" onSubmit={submit}>
          <input
            aria-label="Report a problem or request a capability"
            placeholder='e.g. "The collection dashboard is showing incorrect numbers." or "We need AI to improve agent productivity."'
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            maxLength={4000}
          />
          <button
            className="primary intake-btn"
            disabled={busy || !prompt.trim()}
          >
            <PlusCircle size={16} />
            {busy ? "Starting…" : "Start AI Intake"}
          </button>
        </form>
      </section>

      <div className="kpi-grid">
        {kpis.map(([label, value, tone]) => (
          <div key={label} className={"card kpi-card " + tone}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>

      <div className="ops-grid">
        <section className="card pad">
          <div className="section-head">
            <h3>Recent Audit &amp; Workflow Activity</h3>
            <button
              className="link-btn"
              onClick={() => onNavigate("Workflow queue")}
            >
              Manage Workflows <ArrowRight size={14} />
            </button>
          </div>
          {activity.length === 0 ? (
            <p className="muted">
              No workflow activity yet. Submit a request above or run a case in
              Scenario Lab.
            </p>
          ) : (
            <div className="audit-list">
              {activity.map((ev) => (
                <button
                  key={ev.id}
                  className="audit-row"
                  onClick={() => onOpenCase(ev.case_id)}
                >
                  <div>
                    <div className="audit-title">
                      <strong>{ev.kind}</strong> on{" "}
                      <span>{ev.case_title}</span>
                    </div>
                    <p>{ev.body}</p>
                  </div>
                  <div className="audit-meta">
                    <span className="role-tag">{ev.actor}</span>
                    <small>{formatTime(ev.created)}</small>
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="card pad telemetry-card">
          <h3>AI Telemetry &amp; Governance</h3>
          <div className="metric-row">
            <span>Agent Executions</span>
            <b>{telemetry.agent_executions}</b>
          </div>
          <div className="metric-row">
            <span>Tokens Used</span>
            <b>{telemetry.total_tokens}</b>
          </div>
          <div className="metric-row">
            <span>Estimated LLM Cost</span>
            <b>${Number(telemetry.estimated_cost_usd).toFixed(4)}</b>
          </div>
          <div className="metric-row">
            <span>Avg Agent Latency</span>
            <b>{telemetry.avg_latency_ms} ms</b>
          </div>
          <div className="metric-row">
            <span>Open PRD Conflicts</span>
            <b className={telemetry.open_prd_conflicts > 0 ? "text-red" : ""}>
              {telemetry.open_prd_conflicts}
            </b>
          </div>
        </section>
      </div>
    </>
  );
}
