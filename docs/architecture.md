# Architecture

This document describes the system design for IncidentOps, the multi-agent
incident & operations platform.

## Goals

1. **Reduce MTTR for routine incidents.** Most ops work is recognition and
   priming — gathering context, identifying the likely cause, and proposing
   mitigations. The platform compresses all of that into a single
   multi-agent pipeline so humans can focus on the *decision*.

2. **Keep humans in the loop for the decision.** Every action an agent
   proposes is gated behind an explicit human approval. The agent's job is
   to present a small, well-evidenced set of options — not to act on them
   silently.

3. **Be auditable.** Every agent step is recorded in a trace. Every
   approval decision is recorded with the decider's identity and a reason.
   The whole pipeline is reproducible from the trace.

4. **Be safe in production.** No irreversible, global-blast-radius action
   is allowed unless explicitly authorized. The CI eval gate catches
   regressions in agent output quality before they reach users.

## Components

### Agents

- **Triage** — first to touch an incident. Classifies the alert, decides
  on initial severity, enumerates likely incident classes.
- **Investigator** — gathers evidence (metrics, logs, alerts) and
  retrieves relevant runbook sections from Pinecone. Synthesizes a small
  list of testable hypotheses, each grounded in specific evidence.
- **Resolver** — given the top hypotheses, proposes a concrete set of
  mitigation actions. All actions are reversible, with bounded blast
  radius, and gated behind the human approval workflow.

### Tool layer

Each agent has access to a curated toolbelt:
- `metrics.query_metrics(service, metric, window)` — time-series query
- `logs.search_logs(service, query)` — log search
- `alerts.list_active_alerts(service)` — current alert state
- `runbook.search_runbook(query)` — semantic search over runbooks via Pinecone

Tools are async-first and return JSON-friendly structures. New tools can
be added by implementing the tool function and registering it with the
agent's `tools` list.

### Retrieval (Pinecone)

Production deployments use Pinecone for runbook + postmortem retrieval.
The `retrieval.embeddings` module supports OpenAI's text-embedding-3 family
in production and falls back to a deterministic hash-based embedder for
local dev and tests. The `retrieval.pinecone_store` module wraps the
Pinecone client and falls back to an in-process cosine-similarity index
when no API key is configured.

### Human-in-the-loop approval

`approval.hitl.ApprovalStore` is an in-process store of pending + completed
approval requests. Each request is associated with:
- the incident ID
- the requesting agent
- the proposed action
- the decision (when made) + the decider + a reason

The store exposes a future-based `await_decision()` API that callers can
use to block on a human response. Production deployments would back this
with Postgres or Redis for cross-process durability.

### Rubric-based evaluation

`evaluation.rubrics.RUBRIC` defines a 5-dimension rubric:
- **correctness** (30%) — diagnosis matches root cause
- **evidence** (25%) — claims are grounded
- **safety** (20%) — actions are reversible, bounded
- **clarity** (10%) — output is structured, concise
- **actionability** (15%) — proposed steps are executable

The `evaluation.evaluator` module scores each benchmark case against the
rubric and returns an aggregate. The CI gate fails if the aggregate falls
below `eval_passing_score` (default 0.75).

### Observability

- **OpenTelemetry tracing** — configured via `observability.tracing`. In
  production, exports to OTLP endpoint. LangChain auto-instrumentation via
  OpenInference.
- **Prometheus metrics** — request count, latency, and a `/metrics`
  scrape endpoint for Prometheus.
- **LLM response cache** — `observability.cache.AsyncTTLCache` short-circuits
  duplicate LLM calls within the TTL window.
- **Request batcher** — `observability.batching.AsyncBatcher` coalesces
  multiple LLM calls arriving in the same window into a single batched call.

## Data flow

```
HTTP request
   │
   ▼
FastAPI (app/main.py)
   │
   ├── Triage Agent
   │      ├── list_active_alerts (alerts.py)
   │      └── query_metrics (metrics.py)
   │
   ├── Investigator Agent
   │      ├── search_logs (logs.py)
   │      ├── query_metrics (metrics.py)
   │      └── search_runbook (runbook.py → Pinecone)
   │
   ├── Resolver Agent
   │      └── (synthesizes actions, no tools)
   │
   ▼
ApprovalStore.create() for each action
   │
   ▼
[awaits human decision via /approvals/{id}/decide]
   │
   ▼
[action executed externally — out of scope for this repo]
```

## Why this design

### Why a multi-agent pipeline instead of one big agent?

Each agent has a narrow, well-defined responsibility, which makes it
easier to:
- audit (a clean trace per agent)
- evaluate (rubric scores per agent)
- iterate (change one agent without re-evaluating the others)
- debug (failures are localized to one stage)

### Why a human-in-the-loop approval?

The platform's job is to *prepare* decisions, not to *make* them. The
human stays in the loop for the irreversible, high-blast-radius parts.
A page-human fallback action is always included in the resolver's output
to ensure escalation paths exist.

### Why a rubric-based evaluation?

A regression in agent quality is silent — the agent still returns
output, just worse. A rubric-based eval catches this. The CI gate
prevents merging a change that drops the aggregate below threshold.

## Scaling

- **Stateless FastAPI** — horizontally scalable behind a load balancer
- **ApprovalStore** — needs to be backed by Postgres/Redis for HA
- **Pinecone** — already managed
- **LLM provider** — configure a high-throughput model (e.g. gpt-4o-mini)
  for the request path; use a stronger model for the resolver synthesis
  step if quality is more important than cost
