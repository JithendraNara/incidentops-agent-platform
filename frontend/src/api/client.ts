import type {
  ApprovalDecision,
  ApprovalRequest,
  Incident,
  IncidentSeverity,
  IncidentStatus,
  IncidentSummary,
} from "../types/api";

const API_BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listIncidents: (status?: IncidentStatus) =>
    request<IncidentSummary[]>(
      `/incidents${status ? `?status=${status}` : ""}`,
    ),
  getIncident: (id: string) => request<Incident>(`/incidents/${id}`),
  createIncident: (alert: {
    source: string;
    title: string;
    description: string;
    severity: IncidentSeverity;
    service: string;
  }) =>
    request<Incident>(`/incidents`, {
      method: "POST",
      body: JSON.stringify({ alert }),
    }),
  getTrace: (id: string) =>
    request<{
      incident_id: string;
      trace: any[];
      step_count: number;
      total_tokens_in: number;
      total_tokens_out: number;
    }>(`/runs/${id}/trace`),
  listApprovals: () => request<ApprovalRequest[]>(`/approvals?pending_only=true`),
  decideApproval: (
    id: string,
    decision: ApprovalDecision,
    decidedBy: string,
    reason?: string,
  ) =>
    request<ApprovalRequest>(`/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, decided_by: decidedBy, reason }),
    }),
  runEval: () =>
    request<{
      benchmark_count: number;
      passing: number;
      failing: number;
      aggregate_score: number;
      pass_threshold: number;
      results: any[];
    }>(`/eval/run`, { method: "POST" }),
};
