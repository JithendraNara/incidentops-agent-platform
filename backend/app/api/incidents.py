"""Incident management API.

A thin REST surface that orchestrates the multi-agent pipeline:
  POST /incidents                  -> create + run full pipeline
  GET  /incidents                  -> list
  GET  /incidents/{id}             -> detail
  POST /incidents/{id}/investigate -> re-run investigator only
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException

from app.agents.investigator import InvestigatorAgent
from app.agents.resolver import ResolverAgent
from app.agents.triage import TriageAgent
from app.agents.base import safe_run
from app.models.schemas import Incident, IncidentCreate, IncidentStatus, IncidentSummary

router = APIRouter()

# In-memory store for incidents. Production would back this with Postgres
# via the SQLAlchemy session in app.db.session.
_INCIDENTS: dict[uuid.UUID, Incident] = {}


@router.post("", response_model=Incident, status_code=201)
async def create_incident(payload: IncidentCreate) -> Incident:
    """Create a new incident and run the full multi-agent pipeline."""
    incident = Incident(
        alert=payload.alert,
        status=IncidentStatus.TRIAGING,
        severity=payload.alert.severity,
    )
    _INCIDENTS[incident.id] = incident

    context: dict[str, Any] = {"alert": payload.alert.model_dump()}

    # Phase 1: Triage
    triage_agent = TriageAgent()
    triage_result = await safe_run(triage_agent, context)
    context["triage_result"] = triage_result
    incident.severity = triage_result.get("severity", incident.severity)
    incident.trace.extend(triage_agent.trace)
    incident.status = IncidentStatus.INVESTIGATING

    # Phase 2: Investigation
    investigator = InvestigatorAgent()
    investigation_result = await safe_run(investigator, context)
    context["investigation_result"] = investigation_result
    from app.models.schemas import Hypothesis

    incident.hypotheses = [
        Hypothesis(**h) for h in investigation_result.get("hypotheses", [])
    ]
    incident.trace.extend(investigator.trace)

    # Phase 3: Resolver proposes actions, all routed to HITL
    from app.models.schemas import ProposedAction
    from app.approval.hitl import get_approval_store

    resolver = ResolverAgent()
    resolver_result = await safe_run(resolver, context)
    incident.proposed_actions = [
        ProposedAction(**a) for a in resolver_result.get("proposed_actions", [])
    ]
    incident.trace.extend(resolver.trace)

    approval_store = get_approval_store()
    for action in incident.proposed_actions:
        await approval_store.create(incident.id, resolver.name, action)

    incident.status = IncidentStatus.AWAITING_APPROVAL
    return incident


@router.get("", response_model=list[IncidentSummary])
async def list_incidents(status: IncidentStatus | None = None) -> list[IncidentSummary]:
    """List incidents, optionally filtered by status."""
    items = _INCIDENTS.values()
    if status is not None:
        items = [i for i in items if i.status == status]
    return [
        IncidentSummary(
            id=i.id,
            status=i.status,
            severity=i.severity,
            service=i.alert.service,
            title=i.alert.title,
            created_at=i.created_at,
            updated_at=i.updated_at,
        )
        for i in sorted(items, key=lambda x: x.created_at, reverse=True)
    ]


@router.get("/{incident_id}", response_model=Incident)
async def get_incident(incident_id: uuid.UUID) -> Incident:
    """Get the full incident detail, including hypotheses, actions, and trace."""
    inc = _INCIDENTS.get(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return inc


@router.post("/{incident_id}/investigate", response_model=Incident)
async def re_investigate(incident_id: uuid.UUID) -> Incident:
    """Re-run the investigator agent against an existing incident."""
    inc = _INCIDENTS.get(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    investigator = InvestigatorAgent()
    result = await safe_run(
        investigator,
        {
            "alert": inc.alert.model_dump(),
            "triage_result": {
                "severity": inc.severity,
                "likely_classes": [],
            },
        },
    )
    inc.trace.extend(investigator.trace)
    from app.models.schemas import Hypothesis

    inc.hypotheses = [Hypothesis(**h) for h in result.get("hypotheses", [])]
    return inc
