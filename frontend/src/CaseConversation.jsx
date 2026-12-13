import React, { useState } from "react";
import {
  ArrowUpRight,
  ArrowUp,
  ChevronDown,
  GitPullRequest,
  Check,
  MessageSquare,
  Activity,
} from "lucide-react";
import { formatTime, money } from "./WorkspaceApi";

const transitions = {
  "Configuration review": [
    ["align_cutoff", "Apply approved sandbox hours", "Engineer"],
  ],
  "Awaiting review": [["apply", "Approve sandbox fix", "Engineer"]],
  "Tests failed": [
    ["retry", "Retry with branch time"],
    ["escalate", "Escalate to engineering"],
  ],
  "Awaiting approval": [["approve", "Approve requirements", "Product owner"]],
  "Conflict review": [
    ["adopt", "Adopt new scope", "Product owner"],
    ["keep", "Keep previous scope", "Product owner"],
    ["merge", "Merge using decision note", "Product owner"],
  ],
  "In delivery": [["finish_ticket", "Complete next ticket", "Engineer"]],
  "Awaiting confirmation": [
    ["close", "Confirm resolution"],
    ["reopen", "Reopen case"],
  ],
  Closed: [["reopen", "Reopen case"]],
};
function EvidenceDetails({ data }) {
  return (
    <dl className="evidence">
      {Object.entries(data).map(([key, value]) => (
        <React.Fragment key={key}>
          <dt>{key.replaceAll("_", " ")}</dt>
          <dd>
            {typeof value === "object"
              ? JSON.stringify(value, null, 2)
              : String(value)}
          </dd>
        </React.Fragment>
      ))}
    </dl>
  );
}
export default function CaseConversation({
  item,
  role,
  busy,
  send,
  perform,
  openCase,
}) {
  const [message, setMessage] = useState("");
  const [note, setNote] = useState("");
  const [tab, setTab] = useState("Conversation");
  const ctx = item.context;
  const events = item.events.filter(
    (e) =>
      tab === "Activity" ||
      [
        "Message",
        "Response",
        "Verification",
        "Follow-up",
        "Action",
        "Handoff",
      ].includes(e.kind),
  );
  const actions = transitions[item.status] || [];
  const draft = ctx.requirements?.at(-1);
  const classifications = item.events.filter(
    (e) => e.kind === "Decision" && e.detail?.classification,
  );
  const latestClassification = classifications.at(-1);
  const handoff = item.events.filter((e) => e.kind === "Handoff").at(-1);
  const interpretations = item.events.filter(
    (e) => e.kind === "Interpretation",
  );
  const totalTokens = interpretations.reduce(
    (sum, e) => sum + (Number(e.detail?.tokens) || 0),
    0,
  );
  const avgLatency = interpretations.length
    ? Math.round(
        interpretations.reduce(
          (sum, e) => sum + (Number(e.detail?.latency_ms) || 0),
          0,
        ) / interpretations.length,
      )
    : 0;
  const interpreterMode = interpretations.at(-1)?.detail?.mode;
  async function submit(e) {
    e.preventDefault();
    if (message.trim() && (await send(message))) setMessage("");
  }
  return (
    <>
      <div className="detail-heading">
        <div className="eyeline">
          CASE / {item.id.slice(0, 8).toUpperCase()}
        </div>
        <h1>{item.title}</h1>
        <span className="pill">{item.status}</span>{" "}
        <span className="muted">{item.category}</span>
      </div>
      <div className="detail-grid">
        <section className="card conversation">
          <div className="tabs">
            {[
              ["Conversation", MessageSquare],
              ["Activity", Activity],
            ].map(([name, Icon]) => (
              <button
                className={name === tab ? "selected" : ""}
                onClick={() => setTab(name)}
                key={name}
              >
                <Icon size={15} />
                {name}
              </button>
            ))}
          </div>
          <div className="events">
            {events.map((e) => (
              <article
                key={e.id}
                className={"event " + (e.kind === "Message" ? "human" : "")}
              >
                <div className="event-author">
                  <b>{e.actor}</b>
                  <span>
                    {e.kind} · {formatTime(e.created)}
                  </span>
                </div>
                <p>{e.body}</p>
                {Object.keys(e.detail).length > 0 && (
                  <details>
                    <summary>
                      View details <ChevronDown size={13} />
                    </summary>
                    <EvidenceDetails data={e.detail} />
                  </details>
                )}
              </article>
            ))}
          </div>
          <form className="reply-form" onSubmit={submit}>
            <textarea
              aria-label="Case update"
              placeholder="Add context or report a change…"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              maxLength={4000}
            />
            <button disabled={busy || !message.trim()} className="primary">
              <ArrowUp size={15} />
              Send update
            </button>
          </form>
        </section>
        <aside className="case-aside">
          {latestClassification && (
            <section className="card pad">
              <h3>Classification</h3>
              <small>{item.category}</small>
              <p>{latestClassification.body}</p>
              {classifications.length > 1 && (
                <details>
                  <summary>
                    Re-classified {classifications.length - 1} time(s)
                  </summary>
                  {classifications.map((c) => (
                    <p key={c.id}>
                      <strong>
                        {c.detail.previous} → {c.detail.classification}
                      </strong>
                      : {c.body}
                    </p>
                  ))}
                </details>
              )}
            </section>
          )}
          {item.status === "Escalated" && handoff && (
            <section className="card pad">
              <h3>Engineering handoff</h3>
              <p>{handoff.body}</p>
            </section>
          )}
          {ctx.linked_case && (
            <button
              className="outline"
              onClick={() => openCase(ctx.linked_case)}
            >
              Open linked case <ArrowUpRight size={14} />
            </button>
          )}
          {ctx.delivery_attempts && <section className="card pad"><h3>Delivery investigation</h3><small>{ctx.message_id}</small>{ctx.delivery_attempts.map(a=><div key={a.template}><p>{a.template}</p><EvidenceDetails data={a.checks}/></div>)}</section>}
          {ctx.report && (
            <section className="card pad">
              <h3>Payment comparison</h3>
              <small>
                {ctx.report.branch} · {ctx.report.date}
              </small>
              {["dashboard", "finance"].map((key) => (
                <div className="metric-row" key={key}>
                  <span>{key}</span>
                  <b>{money((ctx.verified_report || ctx.report)[key])}</b>
                </div>
              ))}
            </section>
          )}
          {ctx.review && (
            <section className="card pad">
              <h3>
                <GitPullRequest size={16} /> Local pull request
              </h3>
              <p>
                Review #{ctx.review.revision} ·{" "}
                {ctx.review.passed ? "Tests passed" : "Tests failed"}
              </p>
              <details>
                <summary>Code and test output</summary>
                <pre>{ctx.review.diff}</pre>
                <pre>{ctx.review.output}</pre>
              </details>
            </section>
          )}
          {draft && (
            <section className="card pad">
              <h3>Requirements · v{draft.revision}</h3>
              <EvidenceDetails data={draft} />
              {ctx.requirements.slice(0,-1).map(old=><details key={old.revision}><summary>Revision {old.revision} · {old.approval}</summary><EvidenceDetails data={old}/></details>)}
            </section>
          )}
          {ctx.pending_change && (
            <section className="card pad">
              <h3>Requirement conflict</h3>
              <small>Current scope · v{draft?.revision}</small><p>{draft?.scope}</p>
              <small>Proposed by {ctx.change_author || "Requester"}</small>
              <p>{ctx.pending_change}</p>
              {ctx.queued_changes?.length>0 && <small>{ctx.queued_changes.length} additional proposal(s) pending</small>}
            </section>
          )}
          {ctx.tickets && (
            <section className="card pad">
              <h3>Engineering tickets</h3>
              {ctx.tickets.map((t) => (
                <p key={t.title}>
                  <strong>{t.state}</strong> · {t.title}
                </p>
              ))}
            </section>
          )}
          {actions.length > 0 && (
            <section className="card pad">
              <h3>Next action</h3>
              <textarea
                aria-label="Action evidence"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Add verification evidence or a decision note"
              />
              {actions.map(([key, label, needed]) => (
                <button
                  className="outline"
                  disabled={busy || (role && needed && role !== needed)}
                  key={key}
                  onClick={async () => {
                    if (await perform(key, note)) setNote("");
                  }}
                >
                  {label}
                  {needed && role && role !== needed ? " · " + needed : ""}
                </button>
              ))}
            </section>
          )}
          {interpretations.length > 0 && (
            <section className="card pad">
              <h3>Observability & cost</h3>
              <EvidenceDetails
                data={{
                  interpreter: interpreterMode || "Offline",
                  model_calls: interpretations.length,
                  avg_latency_ms: avgLatency,
                  total_tokens: totalTokens,
                }}
              />
            </section>
          )}
        </aside>
      </div>
    </>
  );
}
