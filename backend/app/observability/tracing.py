"""OpenTelemetry tracing configuration."""
from __future__ import annotations

import structlog

from app.config import get_settings

settings = get_settings()

logger = structlog.get_logger()


def configure_tracing() -> None:
    """Configure OpenTelemetry tracing.

    In production, exports to OTLP endpoint if configured. In dev/test,
    uses the no-op tracer to avoid extra dependencies.
    """
    if not settings.otel_exporter_otlp_endpoint:
        logger.info("tracing_disabled", reason="no OTLP endpoint configured")
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": settings.app_name})
        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        # Instrument LangChain if available
        try:
            from openinference.instrumentation.langchain import LangChainInstrumentor

            LangChainInstrumentor().instrument()
        except ImportError:
            logger.warning("openinference_langchain_not_installed")

        logger.info("tracing_enabled", endpoint=settings.otel_exporter_otlp_endpoint)
    except ImportError:
        logger.warning("opentelemetry_not_installed")
