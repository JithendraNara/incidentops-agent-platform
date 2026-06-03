import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";

export function ApprovalQueue() {
  const qc = useQueryClient();
  const [reasonById, setReasonById] = useState<Record<string, string>>({});
  const [decider, setDecider] = useState("oncall@acme.io");

  const approvals = useQuery({
    queryKey: ["approvals"],
    queryFn: () => api.listApprovals(),
    refetchInterval: 3000,
  });

  const decide = useMutation({
    mutationFn: ({
      id,
      decision,
      reason,
    }: {
      id: string;
      decision: "approved" | "rejected";
      reason?: string;
    }) => api.decideApproval(id, decision, decider, reason),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["approvals"] }),
  });

  return (
    <div>
      <h1 className="page-title">Approval Queue</h1>

      <div className="card" style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <span style={{ color: "var(--text-dim)" }}>Acting as:</span>
        <input
          value={decider}
          onChange={(e) => setDecider(e.target.value)}
          style={{
            background: "var(--bg)",
            color: "var(--text)",
            border: "1px solid #1e293b",
            padding: "6px 10px",
            borderRadius: 6,
          }}
        />
      </div>

      {approvals.isLoading && <p>Loading pending approvals…</p>}
      {approvals.data?.length === 0 && (
        <p style={{ color: "var(--text-dim)" }}>No pending approvals. ✅</p>
      )}

      {approvals.data?.map((req) => (
        <div key={req.id} className="card">
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
            <div>
              <strong>{req.action.kind}</strong> on <code>{req.action.target}</code>
            </div>
            <div style={{ color: "var(--text-dim)", fontSize: 12 }}>
              requested by {req.requester} at{" "}
              {new Date(req.requested_at).toLocaleString()}
            </div>
          </div>

          <div style={{ color: "var(--text-dim)", fontSize: 13, marginBottom: 8 }}>
            {req.action.rationale}
          </div>

          <div style={{ fontSize: 12, color: "var(--text-dim)", marginBottom: 12 }}>
            Expected: {req.action.expected_outcome}
            <br />
            Blast radius: {req.action.blast_radius} ·{" "}
            {req.action.reversible ? "reversible" : "⚠ irreversible"}
          </div>

          <input
            placeholder="Reason (optional)"
            value={reasonById[req.id] ?? ""}
            onChange={(e) =>
              setReasonById((s) => ({ ...s, [req.id]: e.target.value }))
            }
            style={{
              width: "100%",
              background: "var(--bg)",
              color: "var(--text)",
              border: "1px solid #1e293b",
              padding: "6px 10px",
              borderRadius: 6,
              marginBottom: 8,
            }}
          />

          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="btn btn-approve"
              disabled={decide.isPending}
              onClick={() =>
                decide.mutate({
                  id: req.id,
                  decision: "approved",
                  reason: reasonById[req.id],
                })
              }
            >
              Approve
            </button>
            <button
              className="btn btn-reject"
              disabled={decide.isPending}
              onClick={() =>
                decide.mutate({
                  id: req.id,
                  decision: "rejected",
                  reason: reasonById[req.id] || "no reason given",
                })
              }
            >
              Reject
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
