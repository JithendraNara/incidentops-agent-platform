"""Run/trace API — exposes the per-incident agent trace."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException

from app.api.incidents import _INCIDENTS

router = APIRouter()


@router.get("/{incident_id}/trace")
async def get_trace(incident_id: uuid.UUID) -> dict:
    """Return the full agent trace for an incident.

    The trace records every step each agent took, including timing,
    token counts, and the inputs/outputs at each step. This is what
    the React trace viewer renders.
    """
    inc = _INCIDENTS.get(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return {
        "incident_id": str(incident_id),
        "trace": [s.model_dump(mode="json") for s in inc.trace],
        "step_count": len(inc.trace),
        "total_tokens_in": sum(s.tokens_in for s in inc.trace),
        "total_tokens_out": sum(s.tokens_out for s in inc.trace),
    }
