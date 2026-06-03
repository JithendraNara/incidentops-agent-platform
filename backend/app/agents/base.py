"""Base agent class shared by Triage, Investigator, and Resolver."""
from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from typing import Any

import structlog

from app.models.schemas import TraceStep

logger = structlog.get_logger()


class BaseAgent(ABC):
    """Reusable scaffolding for all agents in the platform.

    Concrete agents subclass this and implement `run()`. The base class
    handles trace recording, latency timing, and token accounting so
    each agent's behavior is observable through the same surface.
    """

    name: str = "base"

    def __init__(self, tools: list[Any] | None = None) -> None:
        self.tools = tools or []
        self.trace: list[TraceStep] = []

    @abstractmethod
    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent's job. Returns a structured result dict."""

    def record_step(
        self,
        action: str,
        input_: dict[str, Any],
        output: dict[str, Any],
        duration_ms: float,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> TraceStep:
        step = TraceStep(
            step_id=uuid.uuid4(),
            agent=self.name,
            action=action,
            input=input_,
            output=output,
            duration_ms=duration_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        self.trace.append(step)
        logger.info(
            "agent_step",
            agent=self.name,
            action=action,
            duration_ms=duration_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        return step

    @staticmethod
    def timed() -> tuple[float, float]:
        """Return a (start, end) tuple for timing an operation."""
        return time.perf_counter(), time.perf_counter()


async def safe_run(agent: BaseAgent, context: dict[str, Any]) -> dict[str, Any]:
    """Wrap an agent's run() with top-level error capture.

    Agents that raise don't kill the incident pipeline — they record
    a trace step with the error and return a partial result.
    """
    try:
        return await agent.run(context)
    except Exception as exc:  # noqa: BLE001
        logger.error("agent_failed", agent=agent.name, error=str(exc))
        return {
            "agent": agent.name,
            "success": False,
            "error": str(exc),
            "trace": [s.model_dump() for s in agent.trace],
        }
