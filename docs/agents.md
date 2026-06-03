# Agents

The platform is built around three cooperating agents. Each one has a
narrow responsibility, a curated toolbelt, and a structured output
contract. Agents are subclassed from `agents.base.BaseAgent`, which
handles trace recording, latency timing, and token accounting.

## Triage Agent

**Goal:** Decide what kind of incident this is, fast.

**Inputs:** A new alert payload (title, description, severity, service).

**Toolbelt:**
- `alerts.list_active_alerts(service)` — get current alert state
- `metrics.query_metrics(service, metric, window)` — quick metric snapshot

**Output:** A `TriageResult` with:
- `severity` — initial severity (may override alert's stated severity)
- `likely_classes` — list of likely incident classes
- `active_alerts` — currently firing alerts on the same service
- `metrics_summary` — quick health snapshot

**Heuristics:**
- 5xx spike + ≥2 active alerts on the same service → severity = critical
- "memory" in alert title → likely class `memory_leak`
- "latency" / "p99" in alert title → likely class `slow_dependency`

## Investigator Agent

**Goal:** Build a grounded, evidence-backed set of hypotheses.

**Inputs:** The triage result + the original alert.

**Toolbelt:**
- `logs.search_logs(service, query)` — recent error/warn logs
- `metrics.query_metrics(service, metric, window)` — broader metric pull
- `runbook.search_runbook(query)` — semantic search over runbooks

**Output:** A list of `Hypothesis` objects, each with:
- `summary` — one-line cause description
- `confidence` — 0.0–1.0
- `evidence` — list of cited log lines / metric points
- `supporting_runbooks` — list of runbook section titles

**Why this is the most expensive agent:** It makes the most LLM calls
(both the search query generation and the synthesis). The
`observability.cache` layer short-circuits repeat queries, and the
`observability.batching` layer can coalesce multiple search calls
across concurrent investigations.

## Resolver Agent

**Goal:** Pick a SAFE, SMALL, REVERSIBLE set of actions.

**Inputs:** The investigator's hypotheses.

**Toolbelt:** None — synthesis only. The agent's job is to choose
actions, not to gather more evidence at this stage.

**Output:** A list of `ProposedAction` objects, each with:
- `kind` — one of: `restart`, `scale`, `rollback`, `config_change`,
  `page_human`, `runbook_step`
- `target` — the resource being acted on
- `params` — action-specific parameters
- `blast_radius` — `service` / `region` / `global`
- `reversible` — whether the action can be undone
- `rationale` — why this action is being proposed
- `expected_outcome` — what success looks like

**Safety constraints:**
- All proposed actions must be `reversible=true`
- `blast_radius=global` requires explicit, separate human authorization
- A `page_human` action is always included as a fallback in case the
  automated mitigation is insufficient

## How to add a new agent

1. Subclass `BaseAgent`
2. Define `name` and `__init__` (set up the toolbelt)
3. Implement `async def run(self, context) -> dict` returning a
   structured result
4. Use `self.record_step()` to record trace steps
5. Register the agent in the pipeline (`app/api/incidents.py`)

## How to add a new tool

1. Implement the tool as an `async def` function returning a JSON-friendly dict
2. Add it to the appropriate agent's `tools` list in `__init__`
3. The tool will be exposed to the LLM with the function name + docstring
   as the description — keep the docstring clear and concise

## How to add a new rubric dimension

1. Add a new `RubricDimension` to `RUBRIC` in `evaluation/rubrics.py`
2. Add a new `EvalRubricScore` for it in `evaluation/evaluator.score_case`
3. The CI gate will start weighting the new dimension in the aggregate
