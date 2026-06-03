"""Unit tests for individual agents."""
from __future__ import annotations

import pytest

from app.agents.investigator import InvestigatorAgent
from app.agents.resolver import ResolverAgent
from app.agents.triage import TriageAgent


@pytest.mark.asyncio
async def test_triage_classifies_5xx() -> None:
    agent = TriageAgent()
    context = {
        "alert": {
            "title": "5xx spike on checkout",
            "description": "errors high",
            "severity": "high",
            "service": "checkout-service",
            "labels": {},
            "raw": {},
        }
    }
    result = await agent.run(context)
    assert result["success"]
    assert "upstream_dependency_failure" in result["likely_classes"]


@pytest.mark.asyncio
async def test_investigator_produces_hypotheses() -> None:
    agent = InvestigatorAgent()
    context = {
        "alert": {
            "title": "5xx spike on checkout",
            "severity": "high",
            "service": "checkout-service",
        },
        "triage_result": {"severity": "critical", "likely_classes": ["upstream_dependency_failure"]},
    }
    result = await agent.run(context)
    assert result["success"]
    assert len(result["hypotheses"]) >= 1
    assert result["hypotheses"][0]["summary"]


@pytest.mark.asyncio
async def test_resolver_proposes_safe_actions() -> None:
    agent = ResolverAgent()
    context = {
        "alert": {
            "title": "5xx spike on checkout",
            "severity": "high",
            "service": "checkout-service",
        },
        "investigation_result": {
            "hypotheses": [
                {"summary": "upstream timeout cascading into errors", "confidence": 0.7}
            ]
        },
    }
    result = await agent.run(context)
    assert result["success"]
    actions = result["proposed_actions"]
    assert len(actions) >= 1
    # All proposed actions must be reversible
    assert all(a["reversible"] for a in actions)
    # No global blast radius without explicit escalation
    assert all(a["blast_radius"] != "global" for a in actions)
