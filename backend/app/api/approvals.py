"""Approval management API."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException

from app.approval.hitl import get_approval_store
from app.models.schemas import ApprovalDecisionRequest, ApprovalRequest

router = APIRouter()


@router.get("", response_model=list[ApprovalRequest])
async def list_approvals(pending_only: bool = True) -> list[ApprovalRequest]:
    """List approval requests, filtered by default to pending only."""
    store = get_approval_store()
    if pending_only:
        return await store.list_pending()
    return await store.list_for_incident(uuid.uuid4())  # placeholder for full list


@router.get("/{approval_id}", response_model=ApprovalRequest)
async def get_approval(approval_id: uuid.UUID) -> ApprovalRequest:
    store = get_approval_store()
    req = await store.get(approval_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    return req


@router.post("/{approval_id}/decide", response_model=ApprovalRequest)
async def decide(approval_id: uuid.UUID, body: ApprovalDecisionRequest) -> ApprovalRequest:
    """Approve or reject a pending approval request.

    This is the explicit human gate. Every proposed Resolver action
    waits here until a human decides. The request is recorded with
    the decider's identity and an optional reason for audit.
    """
    store = get_approval_store()
    try:
        return await store.decide(
            approval_id,
            body.decision,
            body.decided_by,
            body.reason,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Approval not found")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
