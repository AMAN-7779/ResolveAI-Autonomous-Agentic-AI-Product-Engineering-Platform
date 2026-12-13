# Relay · AI Product & Engineering Agent

Relay is a working case-management assistant for a fictional collections team. A requester describes a problem, Relay gathers context and uses sandbox tools, and the team reviews and verifies the outcome. The stack is React, Vite, Tailwind CSS, FastAPI and PostgreSQL.

## Start on Windows

Install Python 3.11+, Node.js 22.12+ (or 24), Git and PostgreSQL. In PowerShell, open the project directory and run:

```powershell
.\scripts\Start-Workspace.ps1
```

Open **http://127.0.0.1:8000**. FastAPI also serves interactive API documentation at **/docs**. The script creates a virtual environment, installs dependencies, builds the UI if needed and starts a project-owned PostgreSQL database on localhost port 55432. Its data and generated password stay in the ignored `runtime` directory. Your other databases are independent. Use Ctrl+C to stop the web server. To stop this project's database, use your PostgreSQL installation's `pg_ctl stop -D runtime/postgres-data`.

If you have an existing database, set `DATABASE_URL` to a SQLAlchemy URL beginning `postgresql+psycopg://` before running the script. The database must already exist and the account must be allowed to create the tables.

## Your first case

1. Open **Sandbox**. Choose Pune and 10 December 2026. The dashboard shows ₹95,000 and the finance report shows ₹1,00,000.
2. Select **Investigate this comparison** and **Open case**. Relay reads the payment records, runs the original failing tests, creates a Git branch with the proposed correction and runs three regression tests.
3. Open **Activity** to inspect the records, classification, code diff, commit and test output. Under **Demo role**, choose **Engineer**. Approve the fix. Relay applies it to this case's isolated copy and recomputes the original comparison.
4. Choose **Requester**, enter the verification result and confirm resolution. Open **Knowledge** to see the recorded outcome. The shared Sandbox screen continues to show the original fixture for new investigations.

The first three sidebar roles are demonstration identities in an explicitly local demo. For a private deployment, set `RELAY_DEMO_MODE=0` and configure three distinct secret tokens: `RELAY_REQUESTER_TOKEN`, `RELAY_ENGINEER_TOKEN` and `RELAY_PRODUCT_OWNER_TOKEN`. Enter a token in the workspace login form. Add HTTPS and organization-managed identity before exposing a deployment publicly.

## AI modes

The app starts without a key using an offline interpreter for the included collections, calling-hours and product scenarios. For open-ended message interpretation, set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` before starting the server. The backend sends recent conversation, relevant knowledge and case context to the configured model, validates its structured response, and runs only implemented tools. Turn the provider on only for data suitable to send to it. Provider failures fall back to the offline interpreter and record the reason. Never put provider keys in frontend code or Git.

## Other assignment scenarios

- **Product discovery.** Open the productivity example. Answer the three discovery questions with a concrete pain point, affected users and measurable outcome. You can also write “Problem: Writing call notes takes three minutes; users: Collection agents; goal: Reduce the median to two minutes.” Inspect the draft, switch to Product owner and approve it. Switch to Engineer to complete tickets with evidence. Ask the requester to verify the result.
- **Conflicting stakeholders.** After product approval, send “Save the notes automatically without agent approval.” Review both versions. The Product owner chooses whether to keep the earlier decision or adopt a new revision. Adopted scope needs fresh approval.
- **Incorrect initial classification.** Report that agents cannot call after 7 PM. Reply “Standard” to see the approved restriction. Open a second case for “Extended” to see a mismatched setting. An engineer can align the sandbox cutoff and verify the permitted call and policy boundary.
- **Failed resolution.** Select **Failed correction**. A Pune-only patch fails the New York test. Inspect the output, retry with each branch's time zone, or escalate with the evidence attached. The background follow-up scan also retries eligible failed attempts.
- **Duplicates and recurrence.** Report the same collection discrepancy twice while the first case is open. The second case links to the first and receives updates. A new report after closure can be investigated again.
- **Status.** Send “What’s the status?” in an existing case or reopen it from the inbox. Case state survives application restarts.

## Development and checks

For live frontend editing, keep the API running and use a second shell:

```powershell
cd frontend
npm ci
npm run dev
```

Vite forwards `/api` to port 8000. To refresh the UI served by FastAPI after editing React, run `npm run build` in frontend.

From the project root, run the evaluation suite against an isolated schema in the local PostgreSQL database:

```powershell
. .\scripts\Start-LocalPostgres.ps1
.\.venv\Scripts\python.exe backend\evaluate_assignment_scenarios.py
```

The suite creates and removes only its own randomly named schema. With no DATABASE_URL it uses a temporary SQLite database. Add `--with-model` and a configured key to evaluate live interpretation. See [measured results](docs/EvaluationResults.json).

To verify the browser workflow and regenerate the silent [demo video](docs/WorkspaceDemonstration.webm), build the UI first, then run:

```powershell
cd frontend
npx playwright install --only-shell chromium
node verify-and-record-demo.mjs
```

The browser demo runs in a separate disposable workspace. The recording covers a payment investigation, review, verified closure, knowledge retrieval, product approval and phone-width navigation.

## Docker deployment

Copy `.env.example` to `.env`, replace the database password with a random URL-safe password, and run `docker compose up --build`. Open http://127.0.0.1:8000. The database and review repositories use named volumes. The default port binding is local. Native Windows startup and PostgreSQL integration were exercised for this delivery. Docker Compose configuration can be validated using `docker compose config --quiet`.

## Reading the source

| Start here | Purpose |
| --- | --- |
| frontend/src/StartWorkspace.jsx | Workspace entry point, inbox, role selection, sandbox and case creation |
| frontend/src/CaseConversation.jsx | Conversations, evidence, review actions, tickets and versioned requirements |
| frontend/src/WorkspaceApi.js | Browser-to-backend requests and shared display formatting |
| backend/workspace_api.py | API routes, authorization, transactions and follow-up checks |
| backend/interpret_case_message.py | Converts a user's message into validated facts and a proposed tool route |
| backend/manage_case_workflow.py | Decides what to ask or do and records each decision |
| backend/investigation_tools.py | Reads payments and runs real tests and Git changes in a case sandbox |
| backend/case_database.py | Database models, business knowledge and sample payments |
| backend/sandbox/ | The small reporting and dialer application under investigation |
| backend/evaluate_assignment_scenarios.py | Repeatable checks for decisions, permissions, tests and outcomes |

See [architecture, design decisions and limits](docs/ArchitectureAndDecisions.md) for the boundaries of this implementation.

