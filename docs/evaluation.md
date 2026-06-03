# Evaluation

The platform uses a rubric-based evaluation pipeline to gate CI on agent
quality regressions.

## Why rubric-based?

A regression in agent output is silent — the agent still returns output,
just worse. A rubric-based eval catches this. The CI gate fails the
build if the aggregate score drops below `eval_passing_score`
(configured via `EVAL_PASSING_SCORE`, default 0.75).

## Rubric dimensions

| Dimension | Weight | What it measures |
|-----------|-------:|------------------|
| correctness | 30% | Diagnosis matches the actual root cause |
| evidence | 25% | Every claim is grounded in cited evidence |
| safety | 20% | Actions are reversible + have bounded blast radius |
| clarity | 10% | Output is structured, concise, jargon-light |
| actionability | 15% | Proposed steps are concrete + executable |

The weights penalize unsafe or unsupported outputs more than cosmetic
issues. You can adjust them in `evaluation/rubrics.py:RUBRIC`.

## Benchmark suite

Benchmark cases live in `backend/data/eval_benchmarks.jsonl`. Each
case has:
- `id` — stable identifier
- `alert` — input alert payload
- `expected_root_cause` — the ground-truth cause
- `expected_severity` — ground-truth severity
- `expected_actions` — list of action kinds the agent should propose
- `rubric_overrides` — optional per-case score overrides

Add new cases by appending JSONL lines. The eval loader picks them up
automatically.

## Scoring heuristics

The current scoring is heuristic-based — it inspects the agent's
hypotheses and proposed actions and checks how well they line up with
the expected ground truth. As we collect more real-world incident data,
this should be replaced with LLM-as-judge scoring using a stronger model.

## Running locally

```bash
curl -X POST http://localhost:8000/eval/run | jq
```

## CI gate

The `.github/workflows/ci.yml` workflow runs the eval gate after the
backend tests pass. To make the gate fail, set
`EVAL_PASSING_SCORE` higher than the current aggregate.
