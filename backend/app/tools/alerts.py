"""Mock alerting system tool.

Returns the current active alerts for a service. In production, this
would call PagerDuty / Opsgenie / a Prometheus Alertmanager API.
"""
from __future__ import annotations

import uuid
from typing import Any


async def list_active_alerts(service: str) -> list[dict[str, Any]]:
    """Return synthetic active alerts for `service`."""
    return [
        {
            "id": str(uuid.uuid4()),
            "service": service,
            "name": f"{service}HighErrorRate",
            "severity": "high",
            "active_since": "2026-06-01T11:55:00Z",
            "labels": {"env": "prod", "region": "us-east-1"},
        },
        {
            "id": str(uuid.uuid4()),
            "service": service,
            "name": f"{service}LatencyP99High",
            "severity": "medium",
            "active_since": "2026-06-01T11:50:00Z",
            "labels": {"env": "prod", "region": "us-east-1"},
        },
    ]


async def acknowledge_alert(alert_id: str, by: str) -> dict[str, Any]:
    """Acknowledge an alert (idempotent in production)."""
    return {"alert_id": alert_id, "acknowledged_by": by, "status": "acknowledged"}
