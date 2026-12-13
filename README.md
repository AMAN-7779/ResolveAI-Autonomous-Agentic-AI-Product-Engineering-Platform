# Mira — Autonomous AI Product & Engineering Agent

Mira is an AI-powered platform that helps product, engineering and operations teams manage business problems from the initial request to a verified resolution.

Instead of simply creating tickets, Mira understands the problem, asks follow-up questions, investigates issues, proposes solutions and tracks progress until closure. Human approval is required for sensitive actions.

## Features

- **Intelligent requirement gathering:** Understands natural-language requests, remembers context and asks relevant follow-up questions.
- **Dynamic classification:** Identifies bugs, new features, enhancements, configuration issues and duplicate requests. Revises decisions when new evidence appears.
- **Autonomous bug investigation:** Examines sandbox records, identifies root causes, prepares fixes in isolated Git branches, runs tests and prepares local pull requests for engineer review.
- **Product management:** Generates versioned Product Requirements Documents (PRDs), acceptance criteria, success metrics and engineering tickets. Preserves approved requirements when conflicts arise.
- **Workflow management:** Tracks approvals, blockers, follow-ups and resolution verification.
- **Knowledge management:** Retrieves historical issues, business rules and verified outcomes, and flags disputed or outdated information.
- **Security and observability:** Role-based access control, human approvals, audit history, token usage, estimated AI cost and latency tracking.
- **Failure recovery:** Revisits assumptions and escalates unresolved issues with investigation evidence.

## How Mira Works

```mermaid
flowchart TD
    A[User submits a request] --> B[Understand and gather context]
    B --> C{Enough information?}
    C -->|No| B
    C -->|Yes| D{Classify request}
    D -->|Bug| E[Investigate and test sandbox fix]
    D -->|Feature or enhancement| F[Draft PRD and resolve conflicts]
    D -->|Configuration or duplicate| G[Check rules and existing cases]
    E -->|Tests fail| H[Reinvestigate or escalate]
    E -->|Tests pass| I[Engineer review]
    F --> J[Product owner approval]
    J --> K[Create engineering tickets]
    I --> L[Track progress and verify outcome]
    K --> L
    G --> L
    H --> L
    L --> M{Resolution verified?}
    M -->|No| B
    M -->|Yes| N[Close case and save knowledge]
```

The diagram shows the main resolution paths, not a fixed questionnaire. Classification and investigation can change as new information becomes available.

## Tech Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS, Lucide |
| Backend | Python 3.11+, FastAPI, SQLAlchemy |
| Database | PostgreSQL |
| AI | Google Gemini, structured output validation, offline interpreter fallback |
| Authentication | Argon2id, session authentication, OAuth |
| Testing | Python evaluation scripts, Playwright |
| Deployment | Docker, Docker Compose, PowerShell |

## Application Modules

| Module | Purpose |
| --- | --- |
| Dashboard | Request intake, case statistics and AI telemetry |
| Case Inbox | Conversations, investigations, PRDs and case history |
| Workflow Queue | Pending work, approvals and responsible roles |
| Scenario Lab | Demonstrates the five assignment scenarios |
| Evaluations | Displays saved evaluation results |
| Knowledge | Historical knowledge and policy review |
| Sandbox | Safe environment for bug investigation and testing |

## Project Structure

```text
ResolveAI-Autonomous-Agentic-AI-Product-Engineering-Platform/
├── backend/       # API, AI interpretation, workflows, tools and tests
├── frontend/      # React application and browser verification
├── docs/          # Architecture, decisions, evaluations and demo
├── scripts/       # Windows setup and launch scripts
├── .dockerignore  # Excludes local files from Docker builds
├── .env.example   # Environment configuration template
├── .gitignore     # Excludes secrets and generated files
├── compose.yaml   # Docker Compose configuration
├── Dockerfile     # Application container build
└── README.md      # Project documentation
```

Local-only files and folders such as `.env`, `.venv/`, `.ruff_cache/` and generated `runtime/` data are intentionally omitted from the repository tree. Keep them out of Git; retain any required runtime fixtures in source-controlled locations.

## Getting Started

### Prerequisites

Python 3.11+, Node.js 22+, Git and PostgreSQL (for local setup), or Docker with Docker Compose.

Run the following commands from the root of the cloned repository.

### Option 1: Windows quick start

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\scripts\Start-Workspace.ps1
```

The script starts local PostgreSQL, installs dependencies if needed, builds the frontend and starts the application.

- Application: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

### Option 2: Development mode

After running the initial setup, open two PowerShell terminals at the repository root.

**Terminal 1 — Backend:**

```powershell
. .\scripts\Start-LocalPostgres.ps1
.\.venv\Scripts\python.exe -m uvicorn workspace_api:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Frontend:**

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards API requests to the backend on port 8000.

### Option 3: Docker

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Set a strong POSTGRES_PASSWORD in .env before starting.
docker compose up --build
```

Open http://127.0.0.1:8000.

## Environment Configuration

Configure the `.env` file using `.env.example`.

- `GEMINI_API_KEY`: Enables live Gemini interpretation. Without a key, Mira uses its offline interpreter.
- `DATABASE_URL`: Connects to an existing PostgreSQL database when needed. The local setup uses port 55432.
- `RELAY_DEMO_MODE=1`: Enables local role-switching demonstrations for Requester, Engineer and Product owner. Keep demo mode disabled outside local demonstrations.
- `POSTGRES_PASSWORD`: Set a strong password for Docker deployment.

See [Account and Model Setup](docs/AccountAndModelSetup.md) for OAuth configuration and live model verification.

Never commit `.env`, API keys, database credentials or OAuth secrets.

## Assignment Demonstration Scenarios

Open **Scenario Lab** from the sidebar to explore the five mandatory scenarios.

| Scenario | Mira's behaviour |
| --- | --- |
| Ambiguous bug | Asks for branch, date and reference report; identifies a missing ₹5,000 payment caused by timezone grouping; prepares a sandbox fix, tests it and requests engineer review. |
| Ambiguous requirement | Clarifies the goal of improving agent productivity and creates a versioned PRD without inventing business baselines. |
| Incorrect classification | Checks calling-hours policies and campaign settings before deciding whether a 7 PM calling restriction is intentional or a configuration issue. |
| Conflicting information | Preserves approved requirements, highlights conflicting stakeholder requests and waits for product owner approval. |
| Failed resolution | Records failed tests, revisits assumptions and escalates with evidence when the issue cannot be resolved safely. |

## Testing and AI Evaluation

Run from the repository root after completing the local setup:

```powershell
. .\scripts\Start-LocalPostgres.ps1

# 35 evaluation checks covering the assignment scenarios and workflow safeguards
.\.venv\Scripts\python.exe backend\evaluate_assignment_scenarios.py

# Four live Gemini behaviour checks (requires API key)
.\.venv\Scripts\python.exe backend\check_live_model_behavior.py

# Account registration and sign-in tests
.\.venv\Scripts\python.exe backend\test_account_sign_in.py

# Frontend production build
cd frontend
npm run build
```

The evaluation suite covers the five mandatory scenarios, role-based access control, conflict handling and failure recovery. Saved results are available in [EvaluationResults.json](docs/EvaluationResults.json).

## Safety and Current Limitations

- Bug investigation and code changes are performed in an isolated sample application, not an actual production system.
- Pull requests are prepared locally for engineer review; they are not automatically merged into production.
- Sensitive actions and conflicting product decisions require human approval.
- Live AI interpretation requires a Gemini API key. The offline interpreter is a fallback, not a replacement for live model evaluation.
- Sandbox scenarios do not establish that the system can resolve every real-world engineering issue.

## Documentation and Demo

- [Architecture, engineering decisions and limitations](docs/ArchitectureAndDecisions.md)
- [Account and AI model setup](docs/AccountAndModelSetup.md)
- [Saved evaluation results](docs/EvaluationResults.json)

### Application Demonstration

The demonstration showcases Mira’s implemented features and workflows in the actual working application. It was recorded using AI-assisted automation.

- [Watch the application demonstration video](docs/MiraAssignmentDemo.webm)
- [Automated demonstration script](frontend/verify-and-record-demo.mjs)

### Run the application demo

The Playwright demo script provides automated end-to-end verification of the application. Start Mira using the local setup instructions above, then open a separate terminal at the repository root and run:

```powershell
cd frontend
npm install
node verify-and-record-demo.mjs
```

Ensure the required Playwright browser and dependencies are installed and the application is running before executing the script. You can also use **Scenario Lab** to demonstrate the five mandatory scenarios interactively.

## Author

Aman Kumar Rauniyar

Built for the Autonomous AI Product & Engineering Agent assignment.
