"""Human-in-the-loop approval workflow.

Every action proposed by the Resolver agent must pass through `request_approval()`
and remain in `PENDING` state until a human either approves or rejects.
The flow is fully async — callers await the future returned by
`await_decision()` to know when the human responded.
"""
from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from app.models.schemas import ApprovalDecision, ApprovalRequest, ProposedAction


class ApprovalStore:
    """In-process store of pending + completed approval requests.

    Production would back this with Postgres/Redis. The interface is
    intentionally narrow so swapping the backend is straightforward.
    """

    def __init__(self) -> None:
        self._requests: dict[UUID, ApprovalRequest] = {}
        self._waiters: dict[UUID, asyncio.Future[ApprovalRequest]] = {}
        self._lock = asyncio.Lock()

    async def create(
        self, incident_id: UUID, requester: str, action: ProposedAction
    ) -> ApprovalRequest:
        async with self._lock:
            req = ApprovalRequest(
                incident_id=incident_id, requester=requester, action=action
            )
            self._requests[req.id] = req
            loop = asyncio.get_event_loop()
            self._waiters[req.id] = loop.create_future()
            return req

    async def list_pending(self) -> list[ApprovalRequest]:
        async with self._lock:
            return [
                r for r in self._requests.values()
                if r.decision is None
            ]

    async def list_for_incident(self, incident_id: UUID) -> list[ApprovalRequest]:
        async with self._lock:
            return [r for r in self._requests.values() if r.incident_id == incident_id]

    async def get(self, approval_id: UUID) -> ApprovalRequest | None:
        return self._requests.get(approval_id)

    async def decide(
        self,
        approval_id: UUID,
        decision: ApprovalDecision,
        decided_by: str,
        reason: str | None = None,
    ) -> ApprovalRequest:
        async with self._lock:
            req = self._requests.get(approval_id)
            if req is None:
                raise KeyError(f"No approval request with id {approval_id}")
            if req.decision is not None:
                raise ValueError(f"Approval {approval_id} already decided")
            from datetime import datetime

            req.decision = decision
            req.decided_by = decided_by
            req.decision_reason = reason
            req.decided_at = datetime.utcnow()
            waiter = self._waiters.get(approval_id)
            if waiter is not None and not waiter.done():
                waiter.set_result(req)
            return req

    async def await_decision(self, approval_id: UUID, timeout_s: float = 1800.0) -> ApprovalRequest:
        """Block until a decision is made on this approval."""
        waiter = self._waiters.get(approval_id)
        if waiter is None:
            raise KeyError(f"No approval request with id {approval_id}")
        return await asyncio.wait_for(waiter, timeout=timeout_s)


# Module-level singleton
_store: ApprovalStore | None = None


def get_approval_store() -> ApprovalStore:
    global _store
    if _store is None:
        _store = ApprovalStore()
    return _store


async def request_approval(
    incident_id: UUID, requester: str, action: ProposedAction
) -> ApprovalRequest:
    """Convenience helper — creates an approval and returns it.

    Callers that want to block on the decision should call
    `await get_approval_store().await_decision(approval.id)`.
    """
    return await get_approval_store().create(incident_id, requester, action)
