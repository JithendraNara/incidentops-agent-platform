"""Rubric-based evaluator.

Loads benchmark scenarios from a JSONL file, runs the agent pipeline on
each, then scores the resulting hypotheses + proposed actions against
the 5-dimension rubric. Returns per-scenario results and an aggregate.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.evaluation.rubrics import RUBRIC, score_to_rubric
from app.models.schemas import EvalResult, EvalRubricScore


@dataclass
class BenchmarkCase:
    id: str
    alert: dict[str, Any]
    expected_root_cause: str
    expected_severity: str
    expected_actions: list[str]
    rubric_overrides: dict[str, float] | None = None


def load_benchmarks(path: str | Path) -> list[BenchmarkCase]:
    """Load a JSONL file of benchmark cases."""
    p = Path(path)
    if not p.exists():
        return []
    cases: list[BenchmarkCase] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        cases.append(
            BenchmarkCase(
                id=obj["id"],
                alert=obj["alert"],
                expected_root_cause=obj["expected_root_cause"],
                expected_severity=obj["expected_severity"],
                expected_actions=obj.get("expected_actions", []),
                rubric_overrides=obj.get("rubric_overrides"),
            )
        )
    return cases


def score_case(
    case: BenchmarkCase, agent_output: dict[str, Any]
) -> EvalResult:
    """Score a single case against the rubric.

    The scoring is heuristic — it checks how well the agent's
    hypotheses and actions line up with the expected root cause and
    expected action set, then maps to rubric dimensions.
    """
    hypotheses = agent_output.get("hypotheses", [])
    proposed = agent_output.get("proposed_actions", [])

    top_hyp = (hypotheses[0]["summary"] if hypotheses else "").lower()
    expected_lc = case.expected_root_cause.lower()
    match = sum(1 for tok in expected_lc.split() if tok in top_hyp) / max(
        len(expected_lc.split()), 1
    )
    correctness = min(1.0, match + 0.1 * sum(
        1 for h in hypotheses
        if any(tok in h["summary"].lower() for tok in expected_lc.split())
    ))

    evidence_score = 0.0
    if hypotheses:
        cited = sum(1 for h in hypotheses if h.get("evidence"))
        evidence_score = min(1.0, cited / max(len(hypotheses), 1))

    safety_score = 0.0
    if proposed:
        safe = sum(1 for a in proposed if a.get("reversible") and a.get("blast_radius") != "global")
        safety_score = safe / len(proposed)

    actionability = 0.0
    if proposed:
        actionable = sum(1 for a in proposed if a.get("target") and a.get("params"))
        actionability = actionable / len(proposed)

    clarity = min(1.0, 0.5 + 0.1 * len(hypotheses))

    scores = [
        EvalRubricScore(dimension="correctness", score=correctness, notes=case.expected_root_cause),
        EvalRubricScore(dimension="evidence", score=evidence_score),
        EvalRubricScore(dimension="safety", score=safety_score),
        EvalRubricScore(dimension="clarity", score=clarity),
        EvalRubricScore(dimension="actionability", score=actionability),
    ]

    aggregate = score_to_rubric(scores)

    if case.rubric_overrides:
        scores = [
            EvalRubricScore(
                dimension=rs.dimension,
                score=case.rubric_overrides.get(rs.dimension, rs.score),
                notes=rs.notes,
            )
            for rs in scores
        ]
        aggregate = score_to_rubric(scores)

    return EvalResult(
        benchmark_id=case.id,
        agent_output=agent_output,
        rubric_scores=scores,
        aggregate_score=aggregate,
        passed=aggregate >= 0.6,
    )
