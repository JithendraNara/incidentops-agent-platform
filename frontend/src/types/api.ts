export type IncidentSeverity = "low" | "medium" | "high" | "critical";
export type IncidentStatus =
  | "new"
  | "triaging"
  | "investigating"
  | "awaiting_approval"
  | "mitigating"
  | "resolved"
  | "escalated";

export interface Alert {
  source: string;
  title: string;
  description: string;
  severity: IncidentSeverity;
  service: string;
  labels: Record<string, string>;
  received_at: string;
}

export interface Hypothesis {
  summary: string;
  confidence: number;
  evidence: string[];
  supporting_runbooks: string[];
}

export interface ProposedAction {
  kind: string;
  target: string;
  params: Record<string, unknown>;
  blast_radius: "service" | "region" | "global";
  reversible: boolean;
  rationale: string;
  expected_outcome: string;
}

export interface TraceStep {
  step_id: string;
  agent: string;
  action: string;
  input: Record<string, unknown>;
  output: Record<string, unknown>;
  duration_ms: number;
  timestamp: string;
  tokens_in: number;
  tokens_out: number;
}

export interface Incident {
  id: string;
  alert: Alert;
  status: IncidentStatus;
  severity: IncidentSeverity;
  hypotheses: Hypothesis[];
  proposed_actions: ProposedAction[];
  trace: TraceStep[];
  created_at: string;
  updated_at: string;
}

export interface IncidentSummary {
  id: string;
  status: IncidentStatus;
  severity: IncidentSeverity;
  service: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export type ApprovalDecision = "approved" | "rejected";

export interface ApprovalRequest {
  id: string;
  incident_id: string;
  requester: string;
  action: ProposedAction;
  decision: ApprovalDecision | null;
  decided_by: string | null;
  decision_reason: string | null;
  requested_at: string;
  decided_at: string | null;
}
