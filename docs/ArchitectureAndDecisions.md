# Architecture, decisions and limitations

## Request lifecycle

The browser sends a message to FastAPI with a workspace credential. The API opens a database transaction, loads the case and recent events, retrieves relevant knowledge and invokes the interpreter. The interpreter extracts facts or suggests a clarifying question. The workflow chooses a supported tool, records its input evidence and outcome, and saves the next case state. A response includes the case version. Mutations use row locking and a version check so that an old browser tab cannot silently approve a superseded change.

PostgreSQL stores cases, chronological events, sandbox payments and knowledge articles. Foreign keys connect events to cases. JSONB stores varying evidence, versioned requirements and reviewed commits. The inspector can reconstruct earlier decisions from append-only workflow events. Role tokens identify a role in a single shared workspace. The demo intentionally lets a person switch roles to show approval boundaries.

The sandbox uses a local Git repository per case and attempt. The original rule groups by UTC date. A correction uses the branch's time zone. Regression tests cover midnight in Pune, the previous evening in New York and an ordinary daytime payment. Engineering approval verifies the reviewed commit, reruns tests, merges the change in the sandbox and compares the same report using the merged code. Case-local review records serve as pull requests inside Mira. Remote GitHub PR creation would require a separate authenticated integration.

A background task scans every five minutes while the server runs. It sends in-app reminders for stale work after 24 hours, retries an eligible failed correction and escalates when its retry budget is exhausted. Linked requesters receive updates from the original investigation. A failed outcome can reopen a case. Confirmed outcomes become retrievable knowledge. The knowledge search uses simple word overlap. The interpreter receives a bounded conversation and document window. Interpretation events record latency, usage when available and fallback errors.

## Engineering decision log

| Choice | Alternatives considered | Reason and trade-off |
| --- | --- | --- |
| PostgreSQL with relational records and JSONB | MongoDB, MySQL | Payment comparisons, case ownership and transactional audit updates fit a relational model. JSONB accommodates differently shaped evidence. A database server adds setup overhead. |
| Structured model output and a constrained tool set | Fixed questionnaire, arbitrary model-generated commands | The model can interpret varied language while the backend enforces available operations, permissions and review boundaries. New domains need new trusted tools. |
| Offline interpreter plus optional hosted model | Mandatory paid provider | The evaluation and demos run without a key. The offline vocabulary is narrower and ordinary conversation works best with the provider configured. |
| Local Git code review | Live changes to production or an external source host | Reviewers see an actual diff, commit and regression results. The review stays inside an isolated fixture. |
| Shared case and event store | Chat history alone | Restart recovery, versioned approvals and a timeline are straightforward. Schema evolution needs migration work as the product grows. |
| In-process follow-up scan with database state | Separate queue and worker service | Fewer services for a seven-day prototype. Follow-up pauses while the server is stopped. |
| Human confirmation for final closure | Closing on a successful test alone | The requester can confirm the original operational outcome or reopen the case. |

## Scope and open work

- The provided tools investigate the sample payment, dialer and reminder-delivery applications. Other systems need their own authorized integrations. A general-purpose autonomous coding agent is outside this implementation.
- The local code-review artifact and engineering tickets live in Mira. GitHub, Jira, email, WhatsApp and Slack integrations are not connected. Follow-ups appear in the case timeline.
- Demo mode is for a trusted local audience. Account mode uses named accounts and server-side sessions, with optional role tokens. Enterprise SSO, tenant isolation, secret rotation and tamper-evident external audit storage remain open.
- The offline interpreter supports known example vocabulary and explicit discovery replies. New unsupported issues request evidence. The optional model can make incorrect classifications. Four synthetic live Gemini checks exercised the collections, calling, product and delivery routes. Requirements are drafts for human review.
- Collections data is seeded for specified branches and dates. The dialer fixture uses two campaigns and recorded example times. Verification applies a change to the case copy so original fixtures can be reused.
- Ticket completion and product success measurements use human-submitted evidence. Connecting live product analytics would enable independent verification of pilot metrics.
- Conflicting product feedback is deliberately surfaced for a human decision. General policy conflicts and document authority across external sources require stronger knowledge curation.
- The app runs one API process for the demonstration. Long-running jobs, comprehensive API create-request idempotency, database migrations and distributed worker recovery would be appropriate for a larger deployment. Token counts and durations are recorded. Monetary spend is dependent on the configured provider tariff.
- The measured evaluation report covers the sandbox and offline interpreter. The browser recording uses an isolated SQLite database, while API evaluations were also run against PostgreSQL. Docker engine execution and live provider quality need independent verification in the target environment.

