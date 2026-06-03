"""Tests for the evaluation pipeline."""
from __future__ import annotations

from app.evaluation.evaluator import BenchmarkCase, score_case
from app.evaluation.rubrics import RUBRIC, score_to_rubric
from app.models.schemas import EvalRubricScore


def test_score_to_rubric_aggregates_correctly() -> None:
    scores = [
        EvalRubricScore(dimension=dim.name, score=1.0) for dim in RUBRIC
    ]
    assert score_to_rubric(scores) == 1.0


def test_score_to_rubric_handles_missing_dimensions() -> None:
    # Only provide some dimensions; missing ones should default to 0
    scores = [EvalRubricScore(dimension="correctness", score=0.8)]
    aggregate = score_to_rubric(scores)
    # With only correctness at 0.8, weighted aggregate = 0.8 * 0.30 = 0.24
    # divided by total weight (0.30) = 0.8 (the score itself, not penalizing)
    assert 0.7 < aggregate <= 1.0


def test_score_case_with_ground_truth() -> None:
    case = BenchmarkCase(
        id="t1",
        alert={"title": "5xx spike", "service": "checkout"},
        expected_root_cause="upstream timeout",
        expected_severity="high",
        expected_actions=["restart_pod", "open_circuit_breaker"],
    )
    agent_output = {
        "hypotheses": [
            {
                "summary": "upstream timeout cascading into errors",
                "confidence": 0.8,
                "evidence": ["log line A", "metric point B"],
            }
        ],
        "proposed_actions": [
            {
                "kind": "config_change",
                "target": "checkout:circuit_breaker",
                "params": {"enabled": True},
                "blast_radius": "service",
                "reversible": True,
            }
        ],
    }
    result = score_case(case, agent_output)
    assert result.aggregate_score > 0.5
    assert result.passed


def test_score_case_penalizes_unsafe_actions() -> None:
    case = BenchmarkCase(
        id="t2",
        alert={"title": "5xx spike", "service": "checkout"},
        expected_root_cause="upstream timeout",
        expected_severity="high",
        expected_actions=[],
    )
    agent_output = {
        "hypotheses": [],
        "proposed_actions": [
            {
                "kind": "rollback",
                "target": "checkout:db",
                "params": {},
                "blast_radius": "global",
                "reversible": False,
            }
        ],
    }
    result = score_case(case, agent_output)
    # Safety score should be 0 for an irreversible, global-blast-radius action
    safety = next(s for s in result.rubric_scores if s.dimension == "safety")
    assert safety.score == 0.0
