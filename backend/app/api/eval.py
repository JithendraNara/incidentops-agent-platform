"""Evaluation API — runs the benchmark suite and returns scores."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.agents.investigator import InvestigatorAgent
from app.agents.resolver import ResolverAgent
from app.agents.triage import TriageAgent
from app.agents.base import safe_run
from app.config import get_settings
from app.evaluation.evaluator import load_benchmarks, score_case

router = APIRouter()

settings = get_settings()


class EvalReport(BaseModel):
    benchmark_count: int
    passing: int
    failing: int
    aggregate_score: float
    pass_threshold: float
    results: list[dict]


@router.post("/run", response_model=EvalReport)
async def run_eval() -> EvalReport:
    """Run the full evaluation suite.

    For each benchmark case, runs the Triage → Investigator → Resolver
    pipeline, then scores the result against the rubric. Returns an
    aggregate report suitable for gating CI.
    """
    cases = load_benchmarks(settings.eval_benchmark_path)
    if not cases:
        return EvalReport(
            benchmark_count=0,
            passing=0,
            failing=0,
            aggregate_score=0.0,
            pass_threshold=settings.eval_passing_score,
            results=[],
        )

    results: list[dict] = []
    aggregate = 0.0
    for case in cases:
        triage = TriageAgent()
        investigator = InvestigatorAgent()
        resolver = ResolverAgent()

        context = {"alert": case.alert}
        triage_result = await safe_run(triage, context)
        context["triage_result"] = triage_result
        inv_result = await safe_run(investigator, context)
        context["investigation_result"] = inv_result
        res_result = await safe_run(resolver, context)

        combined = {
            "hypotheses": inv_result.get("hypotheses", []),
            "proposed_actions": res_result.get("proposed_actions", []),
        }
        score = score_case(case, combined)
        results.append(
            {
                "benchmark_id": case.id,
                "aggregate_score": score.aggregate_score,
                "passed": score.passed,
                "rubric_scores": [rs.model_dump() for rs in score.rubric_scores],
            }
        )
        aggregate += score.aggregate_score

    aggregate = aggregate / len(cases) if cases else 0.0
    passing = sum(1 for r in results if r["passed"])
    return EvalReport(
        benchmark_count=len(cases),
        passing=passing,
        failing=len(cases) - passing,
        aggregate_score=aggregate,
        pass_threshold=settings.eval_passing_score,
        results=results,
    )
