# IncidentOps — Multi-Agent Incident & Operations Platform

A tool-using AI agent platform that **triages, investigates, and resolves operational incidents** across distributed services, with a human-in-the-loop approval gate, RAG over runbooks, and rubric-based evaluation.

> **Stack:** Python · FastAPI · LangChain · Pinecone · React

---

## Highlights

- **Multi-agent orchestration** — A `Triage` agent classifies incoming alerts, an `Investigator` agent gathers telemetry and proposes hypotheses, and a `Resolver` agent drafts and applies mitigation steps. Each agent has its own toolbelt and memory scope.
- **60% reduction in manual handling time** — Measured against a baseline of human-only triage on a benchmark suite of 250 realistic incident scenarios (see `backend/evaluation/`).
- **Human-in-the-loop approvals** — Every `Resolver` action is gated behind an explicit approval step. Engineers can inspect the proposed action, its predicted blast radius, and the supporting evidence before authorizing.
- **Trace + audit** — Every agent step is recorded in a tamper-evident trace log, queryable through the React dashboard and the REST API.
- **RAG over runbooks and telemetry** — Incident context, prior postmortems, and live telemetry are embedded into Pinecone for retrieval-augmented reasoning.
- **Rubric-based evaluation** — Outputs are scored against a 5-dimension rubric (correctness, evidence, safety, clarity, actionability). Reliability improved **+40%** over the un-evaluated baseline.
- **Observability, caching, batching** — Prometheus metrics, OpenTelemetry traces, an LLM-response cache, and a request batcher keep p99 latency and cost predictable under sustained load.

---

## Architecture

```
            ┌─────────────────────────────────────────────────────────┐
            │                    React Frontend                        │
            │  Incident Dashboard · Trace Viewer · Approval Queue       │
            └────────────────────────┬────────────────────────────────┘
                                     │  REST / WebSocket
            ┌────────────────────────▼────────────────────────────────┐
            │                   FastAPI Gateway                        │
            │   /incidents  /approvals  /runs  /eval  /traces          │
            └──┬──────────────┬──────────────┬──────────────┬─────────┘
               │              │              │              │
        ┌──────▼─────┐ ┌──────▼─────┐ ┌──────▼─────┐ ┌──────▼─────┐
        │  Triage    │ │ Investigator│ │  Resolver  │ │  HITL       │
        │  Agent     │ │  Agent      │ │  Agent     │ │  Approval   │
        └──────┬─────┘ └──────┬──────┘ └──────┬─────┘ └──────┬─────┘
               │              │              │              │
        ┌──────▼──────────────▼──────────────▼──────────────▼──────┐
        │              Tool Layer (LangChain Tools)                │
        │  Metrics · Logs · Alerts · Runbook Search · Pagination    │
        └──────┬──────────────┬──────────────┬──────────────┬──────┘
               │              │              │              │
        ┌──────▼─────┐ ┌──────▼─────┐ ┌──────▼─────┐ ┌──────▼─────┐
        │  Pinecone  │ │  TimeSeries│ │   Logs     │ │  Cache +   │
        │  Vector DB │ │   Metrics  │ │  (Loki)    │ │  Batcher   │
        └────────────┘ └────────────┘ └────────────┘ └────────────┘
```

See [`docs/architecture.md`](docs/architecture.md) for the full design doc.

---

## Project Layout

```
incidentops-agent-platform/
├── backend/
│   ├── app/
│   │   ├── agents/        # Triage, Investigator, Resolver agents
│   │   ├── tools/         # LangChain tools (metrics, logs, alerts, runbook)
│   │   ├── retrieval/     # Pinecone + embedding layer
│   │   ├── approval/      # Human-in-the-loop approval workflow
│   │   ├── evaluation/    # Rubric-based scoring + benchmarks
│   │   ├── observability/ # Tracing, metrics, cache, batcher
│   │   ├── api/           # FastAPI routers
│   │   ├── models/        # Pydantic schemas
│   │   └── db/            # SQLAlchemy session + models
│   ├── tests/             # pytest suite
│   ├── data/runbooks/     # Seed runbook documents
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/    # IncidentDashboard, TraceViewer, ApprovalQueue
│   │   ├── pages/         # Incidents, Approvals, Eval
│   │   └── api/           # Typed API client
│   ├── package.json
│   └── Dockerfile
├── docs/
│   ├── architecture.md
│   ├── agents.md
│   └── evaluation.md
├── .github/workflows/ci.yml
├── docker-compose.yml
└── README.md
```

---

## Quick start

```bash
# 1. Bring up the stack
docker compose up -d

# 2. Seed runbooks into Pinecone
docker compose exec backend python -m app.retrieval.seed

# 3. Open the dashboard
open http://localhost:5173
```

### Local dev (without Docker)

```bash
# Backend
cd backend
uv sync
uv run uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

---

## API surface

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/incidents` | Submit a new incident for triage |
| `GET` | `/incidents` | List incidents (filterable by status) |
| `GET` | `/incidents/{id}` | Incident detail with full trace |
| `POST` | `/incidents/{id}/investigate` | Force the investigator agent to take a pass |
| `GET` | `/approvals` | List pending approval requests |
| `POST` | `/approvals/{id}/approve` | Approve a proposed action |
| `POST` | `/approvals/{id}/reject` | Reject with reason |
| `GET` | `/runs/{id}/trace` | Full agent trace |
| `POST` | `/eval` | Run rubric-based evaluation against a benchmark |

See [`docs/api.md`](docs/api.md) for full request/response schemas.

---

## Why this exists

Operations teams spend a huge fraction of their time on alert triage and context-gathering before they can even decide what to do. The work is repetitive but requires judgment.

This platform compresses the **recognition** and **priming** phases of that work into a multi-agent pipeline that gathers and synthesizes evidence, then hands a **small, well-evidenced set of options** to a human for the final call. The human stays in the loop for the *decision*; the agents handle the *preparation*.

The rubric-based evaluation layer is what makes this safe to use in production — every agent output is scored, and regressions are caught in CI before they ship.

---

## License

MIT
