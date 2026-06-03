import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import type { Incident, IncidentSeverity } from "../types/api";

export function IncidentDashboard() {
  const qc = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);

  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: () => api.listIncidents(),
    refetchInterval: 5000,
  });

  const detail = useQuery({
    queryKey: ["incident", selected],
    queryFn: () => api.getIncident(selected!),
    enabled: !!selected,
  });

  const create = useMutation({
    mutationFn: api.createIncident,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["incidents"] }),
  });

  return (
    <div>
      <h1 className="page-title">Incidents</h1>

      <div className="card" style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <button
          className="btn btn-approve"
          onClick={() =>
            create.mutate({
              source: "manual",
              title: "Simulated 5xx spike on checkout-service",
              description: "Manual trigger from dashboard",
              severity: "high" as IncidentSeverity,
              service: "checkout-service",
            })
          }
        >
          + Simulate incident
        </button>
        {create.isPending && <span>Running multi-agent pipeline…</span>}
        {create.isSuccess && (
          <span style={{ color: "var(--green)" }}>
            Created {create.data.id.slice(0, 8)}… awaiting human approval
          </span>
        )}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: 24 }}>
        <div>
          <h2 style={{ fontSize: 16, color: "var(--text-dim)" }}>Active ({incidents.data?.length ?? 0})</h2>
          {incidents.isLoading && <p>Loading…</p>}
          {incidents.data?.map((inc) => (
            <div
              key={inc.id}
              className="card"
              style={{
                cursor: "pointer",
                borderColor: selected === inc.id ? "var(--accent)" : undefined,
              }}
              onClick={() => setSelected(inc.id)}
            >
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <strong>{inc.title}</strong>
                <span className={`severity-${inc.severity}`}>{inc.severity}</span>
              </div>
              <div style={{ fontSize: 13, color: "var(--text-dim)" }}>
                {inc.service} · <span className={`status status-${inc.status}`}>{inc.status}</span>
              </div>
            </div>
          ))}
        </div>

        <div>
          {selected && detail.data && <IncidentDetailView incident={detail.data} />}
          {!selected && (
            <p style={{ color: "var(--text-dim)" }}>Select an incident to view detail.</p>
          )}
        </div>
      </div>
    </div>
  );
}

function IncidentDetailView({ incident }: { incident: Incident }) {
  return (
    <div>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>
        {incident.alert.title}{" "}
        <span className={`status status-${incident.status}`}>{incident.status}</span>
      </h2>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: 14, color: "var(--text-dim)" }}>HYPOTHESES</h3>
        {incident.hypotheses.map((h, i) => (
          <div key={i} style={{ marginBottom: 12 }}>
            <div>
              <strong>{h.summary}</strong>{" "}
              <span style={{ color: "var(--text-dim)" }}>
                (confidence {(h.confidence * 100).toFixed(0)}%)
              </span>
            </div>
            {h.evidence.length > 0 && (
              <ul style={{ marginTop: 4, color: "var(--text-dim)", fontSize: 13 }}>
                {h.evidence.map((e, j) => (
                  <li key={j}>{e}</li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: 14, color: "var(--text-dim)" }}>PROPOSED ACTIONS</h3>
        {incident.proposed_actions.map((a, i) => (
          <div key={i} style={{ marginBottom: 8 }}>
            <div>
              <strong>{a.kind}</strong> on <code>{a.target}</code>{" "}
              <span style={{ color: "var(--text-dim)", fontSize: 12 }}>
                ({a.blast_radius} blast radius ·{" "}
                {a.reversible ? "reversible" : "⚠ irreversible"})
              </span>
            </div>
            <div style={{ color: "var(--text-dim)", fontSize: 13 }}>{a.rationale}</div>
          </div>
        ))}
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: 14, color: "var(--text-dim)" }}>AGENT TRACE</h3>
        {incident.trace.map((s) => (
          <div key={s.step_id} className="trace-step">
            <span className="agent">{s.agent}</span>
            <span className="action">{s.action}</span>
            <span className="dur">{s.duration_ms.toFixed(1)}ms</span>
            <span style={{ color: "var(--text-dim)" }}>
              {JSON.stringify(s.output).slice(0, 160)}…
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
