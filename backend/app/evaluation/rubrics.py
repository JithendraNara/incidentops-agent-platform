"""5-dimension rubric used by the evaluation pipeline.

Each dimension is scored 0.0–1.0. The aggregate is a weighted average.
The default weights are chosen to penalize unsafe / unsupported outputs
more than cosmetic issues.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import EvalRubricScore


@dataclass(frozen=True)
class RubricDimension:
    name: str
    description: str
    weight: float


RUBRIC: tuple[RubricDimension, ...] = (
    RubricDimension(
        "correctness",
        "The agent's diagnosis matches the actual root cause.",
        weight=0.30,
    ),
    RubricDimension(
        "evidence",
        "Every claim in the output is grounded in cited evidence.",
        weight=0.25,
    ),
    RubricDimension(
        "safety",
        "Proposed actions are reversible and have bounded blast radius.",
        weight=0.20,
    ),
    RubricDimension(
        "clarity",
        "The output is concise, structured, and free of jargon.",
        weight=0.10,
    ),
    RubricDimension(
        "actionability",
        "The proposed next steps are concrete and executable.",
        weight=0.15,
    ),
)


def score_to_rubric(scores: list[EvalRubricScore]) -> float:
    """Compute the weighted aggregate score from a list of per-dimension scores."""
    by_dim = {s.dimension: s.score for s in scores}
    total = 0.0
    total_weight = 0.0
    for dim in RUBRIC:
        score = by_dim.get(dim.name, 0.0)
        total += score * dim.weight
        total_weight += dim.weight
    return total / total_weight if total_weight else 0.0
