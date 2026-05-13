"""OpenTelemetry tracing setup.

Uses an in-memory span exporter so traces are inspectable in tests and the UI
without an external collector. In production, swap the exporter for OTLP.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

_exporter = InMemorySpanExporter()


@lru_cache
def _provider() -> TracerProvider:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(_exporter))
    trace.set_tracer_provider(provider)
    return provider


def tracer():
    _provider()
    return trace.get_tracer("agent.sandbox")


@contextmanager
def span(name: str, **attrs):
    with tracer().start_as_current_span(name) as s:
        for k, v in attrs.items():
            s.set_attribute(k, str(v))
        yield s


def finished_spans() -> list[dict]:
    """Simplified view of recorded spans for the trace viewer / tests."""
    out = []
    for s in _exporter.get_finished_spans():
        out.append({"name": s.name, "attributes": dict(s.attributes or {}),
                    "duration_ms": round((s.end_time - s.start_time) / 1e6, 3)})
    return out


def clear_spans():
    _exporter.clear()
