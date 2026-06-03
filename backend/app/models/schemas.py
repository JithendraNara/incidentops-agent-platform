"""Pydantic schemas shared across the API and agents."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class IncidentSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(str, Enum):
    NEW = "new"
    TRIAGING = "triaging"
    INVESTIGATING = "investigating"
    AWAITING_APPROVAL = "awaiting_approval"
    MITIGATING = "mitigating"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class AlertSource(str, Enum):
    PROMETHEUS = "prometheus"
    DATADOG = "datadog"
    PAGERDUTY = "pagerduty"
    SENTRY = "sentry"
    CUSTOM = "custom"


class AlertPayload(BaseModel):
    source: AlertSource
    title: str
    description: str
    severity: IncidentSeverity
    service: str
    labels: dict[str, str] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)
    received_at: datetime = Field(default_factory=datetime.utcnow)


class IncidentCreate(BaseModel):
    alert: AlertPayload


class Hypothesis(BaseModel):
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    supporting_runbooks: list[str] = Field(default_factory=list)


class ProposedAction(BaseModel):
    kind: Literal["restart", "scale", "rollback", "config_change", "page_human", "runbook_step"]
    target: str
    params: dict[str, Any] = Field(default_factory=dict)
    blast_radius: Literal["service", "region", "global"] = "service"
    reversible: bool = True
    rationale: str
    expected_outcome: str


class TraceStep(BaseModel):
    step_id: UUID = Field(default_factory=uuid4)
    agent: str
    action: str
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    tokens_in: int = 0
    tokens_out: int = 0


class Incident(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    alert: AlertPayload
    status: IncidentStatus = IncidentStatus.NEW
    severity: IncidentSeverity
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class IncidentSummary(BaseModel):
    id: UUID
    status: IncidentStatus
    severity: IncidentSeverity
    service: str
    title: str
    created_at: datetime
    updated_at: datetime


class ApprovalDecision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"


class ApprovalRequest(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    incident_id: UUID
    action: ProposedAction
    requester: str  # The agent name
    requested_at: datetime = Field(default_factory=datetime.utcnow)
    decision: ApprovalDecision | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_reason: str | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecision
    decided_by: str
    reason: str | None = None


class RunRecord(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    incident_id: UUID
    started_at: datetime = Field(default_factory=datetime.utcnow)
    finished_at: datetime | None = None
    success: bool | None = None
    error: str | None = None


class EvalRubricScore(BaseModel):
    dimension: Literal["correctness", "evidence", "safety", "clarity", "actionability"]
    score: float = Field(ge=0.0, le=1.0)
    notes: str = ""


class EvalResult(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    benchmark_id: str
    agent_output: dict[str, Any]
    rubric_scores: list[EvalRubricScore]
    aggregate_score: float
    passed: bool
    created_at: datetime = Field(default_factory=datetime.utcnow)


class EvalRequest(BaseModel):
    benchmark_path: str | None = None
    pass_threshold: float | None = None
