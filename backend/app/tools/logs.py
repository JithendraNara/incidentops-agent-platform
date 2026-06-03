"""Mock log search tool."""
from __future__ import annotations

import random
from typing import Any


_LOG_TEMPLATES = [
    "{ts} INFO  request completed status=200 duration_ms={dur} path={path}",
    "{ts} WARN  retry attempt={retry} upstream={upstream}",
    "{ts} ERROR upstream timeout after {dur}ms path={path} upstream={upstream}",
    "{ts} ERROR 5xx burst: 12 failures in 30s service={service}",
    "{ts} INFO  cache miss key={key}",
    "{ts} WARN  degraded mode: falling back to secondary",
]


async def search_logs(
    service: str,
    query: str = "error OR warn",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return synthetic log lines matching `query` for `service`."""
    rng = random.Random(service)
    matches: list[dict[str, Any]] = []
    for _ in range(limit):
        template = rng.choice(_LOG_TEMPLATES)
        line = template.format(
            ts="2026-06-01T12:00:00Z",
            dur=rng.randint(50, 5000),
            path=f"/api/v1/{rng.choice(['users', 'orders', 'health'])}",
            upstream=rng.choice(["auth", "billing", "inventory"]),
            retry=rng.randint(1, 3),
            service=service,
            key=f"k:{rng.randint(1000, 9999)}",
        )
        if "error" in line.lower() and "error" in query.lower():
            matches.append({"line": line, "level": "error"})
        elif "warn" in line.lower() and "warn" in query.lower():
            matches.append({"line": line, "level": "warn"})
        elif "error" not in line.lower() and "warn" not in line.lower():
            matches.append({"line": line, "level": "info"})
    return matches
