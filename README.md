# OpsSentinel
**Detect. Investigate. Resolve.**

[![CI](https://github.com/ayushdoesdev/OpsSentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/ayushdoesdev/OpsSentinel/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3674a4)
![React](https://img.shields.io/badge/React-19-328596)

OpsSentinel organizes application failures, source changes and runbook excerpts into an evidence trail for an on-call engineer.

## Demo

Run the [local setup](#getting-started) and select **Explore demo workspace**. No external accounts are required.

[View the dashboard, investigation and report screenshots](#screenshots)

## Overview

A spike in HTTP 500 responses after a deployment is a reason to inspect a change. The investigation ties proposed mechanisms to individual log lines, code excerpts and document passages so the responder can check the explanation before acting.

## Features

- Register, sign in, search incidents, attach logs and mark incidents resolved.
- Review activity by date, severity, service and investigation status. Mean resolution time covers resolved incidents detected in the selected window. Service health reflects open incidents across all dates.
- Watch parallel agents over SSE, navigate cited evidence and download a PDF postmortem.
- Index text PDFs, Markdown and TXT runbooks, troubleshooting notes or prior postmortems.

## Architecture

```mermaid
flowchart TD
  UI[React] <-->|HTTP and SSE| API[FastAPI]
  API --> G[LangGraph]
  G --> A[Azure OpenAI]
  G --> P[Pinecone]
  G --> H[GitHub API]
  API --> DB[(PostgreSQL)]
  G -->|Events and reports| DB
```

See [investigation boundaries](docs/architecture.md) and the local [OpenAPI interface](http://127.0.0.1:8000/docs) when running the API directly. POST requests require the X-Ops header set to 1.

## Agent workflow

1. The supervisor prepares incident context and dispatches the log parser, GitHub inspector and knowledge retriever in parallel.
2. Normalization assigns source IDs. The root cause agent ranks possible mechanisms. Verification requires valid citations and a log observation, then asks a separate model call to assess support in connected mode.
3. If no hypothesis passes, the graph searches again using log text and a wider result set. After this single retry, weak claims remain unresolved.
4. Remediation proposes an action, impact and risk. The postmortem assembles findings and references. Only an operator can resolve the incident.

## Tech stack

| Layer | Implementation |
| --- | --- |
| Workspace | React, Vite, TypeScript, Tailwind, shadcn/ui-style Radix components, Lucide, React Router, TanStack Query, React Hook Form and Zod |
| Visualization | Recharts and React Flow |
| API | FastAPI, Pydantic, async SQLAlchemy, Alembic, PostgreSQL, ReportLab |
| Investigation | LangGraph, LangChain tools and Azure clients, Pinecone, optional LangSmith tracing, RAGAS evaluation |
| Delivery | Docker Compose, nginx and GitHub Actions |

## Getting started

Install Docker with Compose v2. From a clean checkout run

```sh
git clone https://github.com/ayushdoesdev/OpsSentinel.git
cd OpsSentinel
cp .env.example .env
docker compose up --build --wait
```

Open [localhost:8080](http://localhost:8080/login). Compose runs migrations automatically. Use docker compose down to stop services while retaining the database volume.

## Environment variables

Keep secrets in the root .env or the server environment. Use separate databases for demo and connected deployments. Before enabling connected mode, set a random JWT secret, configure the providers and give the invitation code only to trusted operators.

| Setting | Purpose |
| --- | --- |
| DEMO_MODE | Defaults to true. Set false for connected operation. |
| DATABASE_URL, POSTGRES_PASSWORD | Native async SQLAlchemy URL or Compose database password. Replace the local default with a URL-safe secret. |
| JWT_SECRET, SECURE_COOKIE | Use at least 32 random characters in connected mode and enable secure cookies behind HTTPS. Demo sessions expire on restart without a configured key. |
| REGISTRATION_CODE | Connected-mode signups require a shared invitation code of 16–256 characters. Leave it empty to disable new signups. Existing users can still sign in. |
| AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, OPENAI_API_VERSION | Azure resource URL, service credential and supported API version |
| AZURE_CHAT_DEPLOYMENT, AZURE_EMBEDDING_DEPLOYMENT | Deployment names for a tool-capable chat model and an embedding model |
| PINECONE_API_KEY, PINECONE_HOST | Existing dense index with dimensions matching the embedding deployment |
| GITHUB_REPOS, GITHUB_TOKEN | Comma-separated owner/repo allowlist and optional read-only contents token. All registered users can inspect listed repositories. Restrict access to trusted users. |
| LANGSMITH_TRACING, LANGSMITH_API_KEY, LANGSMITH_PROJECT | Optional tracing. Export these to the API process for native development. Traces can include private evidence. |

## Running locally

For native development use Python 3.12, Node 24 and two terminals at the repository root. Without DATABASE_URL, native development uses SQLite.

```sh
python -m venv .venv
source .venv/bin/activate
cd backend
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm run dev
```

Open [Vite](http://localhost:5173/login). It proxies /api to port 8000.

## Demo mode

Each demo session creates a separate account with three investigated scenarios and additional incident history. Open **Incidents**, select a case, then **Start investigation** to replay the graph. Review the workflow, select a citation and open **Postmortem**. **Save to knowledge base** indexes the report for future investigations. This skips the timeline and raw evidence sections. Review the findings for sensitive details before saving.

| Scenario | Evidence to inspect |
| --- | --- |
| Database saturation | Pool occupancy, acquisition timeouts and worker concurrency |
| Faulty deployment | Null coupon exception and the matching pricing change |
| Memory failure | Rising resident memory, latency and container termination |

Demo mode uses synthetic changes, fixture diagnoses and local keyword retrieval. Connected provider failures surface as errors without simulated replacements.

## Testing

With the development environment installed, run from the root

```sh
source .venv/bin/activate
(cd backend && ruff check . && ruff format --check . && python -m pytest -q)
(cd frontend && npm run lint && npm test && npm run build)
```

To evaluate retrieved runbook filenames against demo labels, start Compose and run

```sh
python -m venv .venv/eval
.venv/eval/bin/pip install -r evaluation/requirements.txt
.venv/eval/bin/python evaluation/retrieval.py http://127.0.0.1:8080
```

This checks retrieval precision and recall on fixtures only.

### Browser regression check

With the local demo running on port 8080, use a separate environment to refresh all five screenshots and check the PDF download, knowledge indexing and mobile viewport.

```sh
python -m venv .venv/browser
.venv/browser/bin/pip install playwright
.venv/browser/bin/python -m playwright install chromium
.venv/browser/bin/python demo/capture.py
```

## Project structure

- [backend](backend) contains routes, persistence, graph nodes, migrations and tests.
- [frontend](frontend) contains the React workspace and Vitest suite.
- [demo](demo) holds reproducible scenarios.
- [evaluation](evaluation) contains the isolated RAGAS runner.
- [docs](docs) contains architecture notes and browser captures.

## Technical decisions

LangGraph makes the parallel join and bounded retry explicit. Pinecone provides semantic search with per-user namespaces. The API resolves returned document IDs against owner-scoped records. Passwords use Argon2 and signed HTTP-only session cookies are invalidated on logout. Provider keys stay on the server. Redact sensitive logs before submission.

## Limitations

- Run one API worker. Events and results persist, but interrupted runs are marked failed on restart and require a new investigation.
- GitHub inspection samples five commits from the preceding 48 hours and bounded patch excerpts. Confirm actual deployed revisions independently.
- Model verification is fallible. Missing evidence leads to a request for more observations. No corrective action runs automatically.
- Demo accounts persist. Add retention, quotas and rate limits before exposing the service publicly. PDF extraction requires a text layer.

## Screenshots

### Operations dashboard
![OpsSentinel Dashboard](docs/screenshots/dashboard.png)

### Incident management
![Incident Management](docs/screenshots/incidents.png)

### Live investigation
![Live Investigation](docs/screenshots/investigation.png)

### Agent workflow
![Agent Workflow](docs/screenshots/agent-workflow.png)

### Postmortem report
![Postmortem Report](docs/screenshots/postmortem.png)

## License

[MIT](LICENSE)
