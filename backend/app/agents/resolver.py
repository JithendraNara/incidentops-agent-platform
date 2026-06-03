"""Resolver agent — proposes concrete actions to mitigate the incident.

Every action it proposes is gated behind a human-in-the-loop approval.
The agent is responsible for picking a SAFE, SMALL, REVERSIBLE set of
actions — never an irreversible change without an explicit, separately
authorized approval.
"""
from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.models.schemas import ProposedAction


class ResolverAgent(BaseAgent):
    name = "resolver"

    def __init__(self) -> None:
        super().__init__([])

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        investigation = context["investigation_result"]
        alert = context["alert"]

        start = self.timed()[0]
        actions = self._propose_actions(alert, investigation.get("hypotheses", []))
        elapsed = (self.timed()[1] - start) * 1000

        self.record_step(
            action="propose_actions",
            input_={"alert_id": alert.get("id"), "hypotheses_count": len(investigation.get("hypotheses", []))},
            output={
                "actions_proposed": len(actions),
                "actions": [a.model_dump() for a in actions],
            },
            duration_ms=elapsed,
        )

        return {
            "agent": self.name,
            "success": True,
            "proposed_actions": [a.model_dump() for a in actions],
            "trace": [s.model_dump() for s in self.trace],
        }

    @staticmethod
    def _propose_actions(alert: dict[str, Any], hypotheses: list[dict[str, Any]]) -> list[ProposedAction]:
        """Pick a small, evidence-grounded set of mitigation actions."""
        actions: list[ProposedAction] = []
        service = alert["service"]

        # If the top hypothesis is upstream-related, propose a non-destructive
        # rate-limit + dependency circuit-break combo.
        top = hypotheses[0] if hypotheses else {}
        if "upstream" in top.get("summary", "").lower() or "timeout" in top.get("summary", "").lower():
            actions.append(
                ProposedAction(
                    kind="config_change",
                    target=f"{service}:upstream_circuit_breaker",
                    params={"enabled": True, "failure_threshold": 5, "cooldown_s": 30},
                    blast_radius="service",
                    reversible=True,
                    rationale="Trip the upstream circuit breaker to shed load and let upstream recover.",
                    expected_outcome="5xx rate should drop to ~0 within 60s; if not, escalate.",
                )
            )
            actions.append(
                ProposedAction(
                    kind="runbook_step",
                    target=f"{service}:degraded_mode",
                    params={"mode": "degraded", "fallback": "cache"},
                    blast_radius="service",
                    reversible=True,
                    rationale="Switch to degraded mode with cache fallback to keep user flows alive.",
                    expected_outcome="User requests return cached results with 'degraded' header.",
                )
            )

        # Always include a safe page-human fallback in case the automated
        # mitigation isn't enough.
        actions.append(
            ProposedAction(
                kind="page_human",
                target=f"{service}:oncall",
                params={"severity": "high", "reason": "Investigator confidence below escalation threshold"},
                blast_radius="service",
                reversible=True,
                rationale="If the proposed actions don't bring 5xx back to baseline within 5 min, escalate to on-call.",
                expected_outcome="On-call engineer engaged within their SLA.",
            )
        )

        return actions
