import { useMutation } from "@tanstack/react-query";
import { api } from "../api/client";

export function EvalPage() {
  const run = useMutation({ mutationFn: api.runEval });

  return (
    <div>
      <h1 className="page-title">Evaluation</h1>

      <div className="card" style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <button
          className="btn btn-approve"
          disabled={run.isPending}
          onClick={() => run.mutate()}
        >
          {run.isPending ? "Running benchmark suite…" : "▶ Run benchmark suite"}
        </button>
        {run.data && (
          <span style={{ color: "var(--text-dim)" }}>
            {run.data.benchmark_count} cases · {run.data.passing} passed ·{" "}
            aggregate {(run.data.aggregate_score * 100).toFixed(0)}%{" "}
            {run.data.aggregate_score >= run.data.pass_threshold ? "✅" : "❌"}
          </span>
        )}
      </div>

      {run.data && (
        <>
          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: 14, color: "var(--text-dim)" }}>
              AGGREGATE
            </h3>
            <div style={{ fontSize: 28, fontWeight: 600 }}>
              {(run.data.aggregate_score * 100).toFixed(0)}%
            </div>
            <div style={{ color: "var(--text-dim)", fontSize: 13 }}>
              Threshold: {(run.data.pass_threshold * 100).toFixed(0)}%
            </div>
          </div>

          {run.data.results.map((r: any) => (
            <div key={r.benchmark_id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>{r.benchmark_id}</strong>
                <span style={{ color: r.passed ? "var(--green)" : "var(--red)" }}>
                  {r.passed ? "✓ pass" : "✗ fail"} ·{" "}
                  {(r.aggregate_score * 100).toFixed(0)}%
                </span>
              </div>
              <div style={{ marginTop: 8, display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 8 }}>
                {r.rubric_scores.map((s: any) => (
                  <div key={s.dimension} style={{ textAlign: "center" }}>
                    <div style={{ fontSize: 11, color: "var(--text-dim)" }}>{s.dimension}</div>
                    <div style={{ fontSize: 18, fontWeight: 600 }}>
                      {(s.score * 100).toFixed(0)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
