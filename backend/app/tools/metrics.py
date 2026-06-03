"""Mock time-series metrics tool.

In production, this would call Prometheus / Datadog / CloudWatch.
For local dev and tests we return a deterministic synthetic series
based on the query parameters.
"""
from __future__ import annotations

import math
import time
from typing import Any


async def query_metrics(
    service: str,
    metric: str,
    window_minutes: int = 15,
) -> dict[str, Any]:
    """Return a synthetic metrics series for `service:metric` over `window_minutes`."""
    now = int(time.time())
    # Deterministic seed from service+metric so the same query returns the same series
    seed = abs(hash(f"{service}:{metric}")) % (2**32)
    points = []
    for i in range(window_minutes):
        ts = now - (window_minutes - i) * 60
        # Synth a noisy baseline + a recent spike for realism
        baseline = 50 + (seed % 50)
        spike = 100 if (i > window_minutes - 3 and seed % 3 == 0) else 0
        noise = int(20 * math.sin(i + seed % 7))
        value = max(0, baseline + spike + noise)
        points.append({"ts": ts, "value": value})
    return {
        "service": service,
        "metric": metric,
        "window_minutes": window_minutes,
        "points": points,
        "anomalies": [p for p in points if p["value"] > 90],
    }
