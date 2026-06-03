"""Smoke test for the full agent pipeline."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models.schemas import AlertPayload, AlertSource, IncidentSeverity


@pytest.mark.asyncio
async def test_healthz() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/healthz")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_full_pipeline() -> None:
    alert = AlertPayload(
        source=AlertSource.PROMETHEUS,
        title="5xx spike on checkout-service",
        description="Error rate exceeded 5% for 3 minutes",
        severity=IncidentSeverity.HIGH,
        service="checkout-service",
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Create incident
        r = await ac.post("/incidents", json={"alert": alert.model_dump()})
        assert r.status_code == 201, r.text
        incident = r.json()
        assert incident["status"] == "awaiting_approval"
        assert len(incident["hypotheses"]) >= 1
        assert len(incident["proposed_actions"]) >= 1

        # List incidents
        r = await ac.get("/incidents")
        assert r.status_code == 200
        assert len(r.json()) == 1

        # Get trace
        incident_id = incident["id"]
        r = await ac.get(f"/runs/{incident_id}/trace")
        assert r.status_code == 200
        trace = r.json()
        assert trace["step_count"] >= 3  # Triage + Investigator + Resolver

        # Approvals should be pending
        r = await ac.get("/approvals?pending_only=true")
        assert r.status_code == 200
        pending = r.json()
        assert len(pending) >= 1

        # Approve the first one
        approval_id = pending[0]["id"]
        r = await ac.post(
            f"/approvals/{approval_id}/decide",
            json={"decision": "approved", "decided_by": "oncall@acme.io"},
        )
        assert r.status_code == 200
        assert r.json()["decision"] == "approved"
