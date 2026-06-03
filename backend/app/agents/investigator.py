"""Investigator agent — gathers evidence and proposes hypotheses.

Pulls from metrics, logs, alerts, and the runbook corpus to build a
short list of testable hypotheses. Each hypothesis is grounded in
specific evidence (a log line, a metric point, a runbook section) so
the human reviewer can audit the reasoning.
"""
from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.models.schemas import Hypothesis
from app.tools.logs import search_logs
from app.tools.metrics import query_metrics
from app.tools.runbook import search_runbook


class InvestigatorAgent(BaseAgent):
    name = "investigator"

    def __init__(self) -> None:
        super().__init__([search_logs, query_metrics, search_runbook])

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        triage = context["triage_result"]
        alert = context["alert"]
        service = alert["service"]

        start = self.timed()[0]
        logs = await search_logs(service=service, query="error", limit=10)
        metrics = await query_metrics(service=service, metric="http_requests_5xx_rate")
        runbooks = await search_runbook(
            query=f"{service} {' '.join(triage.get('likely_classes', []))}",
            top_k=3,
        )
        elapsed = (self.timed()[1] - start) * 1000

        hypotheses = self._synthesize_hypotheses(alert, logs, metrics, runbooks)

        self.record_step(
            action="investigate",
            input_={"service": service, "likely_classes": triage.get("likely_classes", [])},
            output={
                "hypotheses": [h.model_dump() for h in hypotheses],
                "log_lines_examined": len(logs),
                "runbook_sections_reviewed": len(runbooks),
            },
            duration_ms=elapsed,
        )

        return {
            "agent": self.name,
            "success": True,
            "hypotheses": [h.model_dump() for h in hypotheses],
            "supporting_runbooks": [r["title"] for r in runbooks],
            "log_excerpts": [l["line"] for l in logs[:5]],
            "trace": [s.model_dump() for s in self.trace],
        }

    @staticmethod
    def _synthesize_hypotheses(
        alert: dict[str, Any],
        logs: list[dict[str, Any]],
        metrics: dict[str, Any],
        runbooks: list[dict[str, Any]],
    ) -> list[Hypothesis]:
        """Build grounded hypotheses from the evidence collected."""
        out: list[Hypothesis] = []
        anomalies = metrics.get("anomalies", [])
        error_lines = [l["line"] for l in logs if l.get("level") == "error"]

        if anomalies and error_lines:
            out.append(
                Hypothesis(
                    summary="Upstream dependency returning 5xx, causing error spike.",
                    confidence=0.78,
                    evidence=[f"5xx anomaly at ts={a['ts']}" for a in anomalies[:2]]
                    + error_lines[:2],
                    supporting_runbooks=[r["title"] for r in runbooks[:1]],
                )
            )

        if any("timeout" in l.lower() for l in error_lines):
            out.append(
                Hypothesis(
                    summary="Network or upstream timeout cascading into user-facing errors.",
                    confidence=0.62,
                    evidence=[l for l in error_lines if "timeout" in l.lower()][:2],
                    supporting_runbooks=[r["title"] for r in runbooks[:2]],
                )
            )

        if any("memory" in a.get("name", "").lower() for a in []):
            out.append(
                Hypothesis(
                    summary="Memory pressure on a single instance.",
                    confidence=0.45,
                    evidence=["OOMKilled events in last 5m"],
                    supporting_runbooks=[],
                )
            )

        if not out:
            out.append(
                Hypothesis(
                    summary="Insufficient evidence for a single root cause. Continuing investigation.",
                    confidence=0.20,
                    evidence=[f"Reviewed {len(logs)} log lines and {len(anomalies)} anomalies."],
                    supporting_runbooks=[r["title"] for r in runbooks[:1]],
                )
            )

        return out
