"""Triage agent — classifies the alert and decides on next actions.

The first agent to touch a new incident. Its job is to:
- Classify the alert into a service category
- Decide on initial severity (overrides the alert's stated severity if
  the agent has higher-confidence information)
- Enumerate likely incident classes so the Investigator can prioritize
"""
from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.tools.alerts import list_active_alerts
from app.tools.metrics import query_metrics


class TriageAgent(BaseAgent):
    name = "triage"

    def __init__(self) -> None:
        super().__init__([list_active_alerts, query_metrics])

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        alert = context["alert"]
        service = alert["service"]

        start = self.timed()[0]
        active_alerts = await list_active_alerts(service)
        metrics = await query_metrics(service=service, metric="http_requests_5xx_rate")
        elapsed = (self.timed()[1] - start) * 1000

        # Heuristic severity: critical if 5xx rate is spiking AND there are
        # already 2+ active alerts on the same service.
        is_spike = bool(metrics.get("anomalies"))
        severity = "critical" if (is_spike and len(active_alerts) >= 2) else alert["severity"]

        likely_classes = self._likely_classes(alert["title"], active_alerts, metrics)

        self.record_step(
            action="classify",
            input_={"alert_title": alert["title"], "service": service},
            output={
                "severity": severity,
                "likely_classes": likely_classes,
                "active_alerts_count": len(active_alerts),
                "anomalies_detected": is_spike,
            },
            duration_ms=elapsed,
        )

        return {
            "agent": self.name,
            "success": True,
            "severity": severity,
            "likely_classes": likely_classes,
            "active_alerts": active_alerts,
            "metrics_summary": {
                "metric": metrics["metric"],
                "anomalies": len(metrics["anomalies"]),
            },
            "trace": [s.model_dump() for s in self.trace],
        }

    @staticmethod
    def _likely_classes(title: str, alerts: list[dict[str, Any]], metrics: dict[str, Any]) -> list[str]:
        """Heuristic mapping from alert text to likely incident classes."""
        text = title.lower()
        classes: list[str] = []
        if "5xx" in text or "error" in text or metrics.get("anomalies"):
            classes.append("upstream_dependency_failure")
            classes.append("capacity_exhaustion")
        if "latency" in text or "p99" in text:
            classes.append("slow_dependency")
            classes.append("queue_backlog")
        if "memory" in text or "oom" in text:
            classes.append("memory_leak")
        if not classes:
            classes.append("unknown")
        return classes
