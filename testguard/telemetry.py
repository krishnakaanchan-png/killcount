from __future__ import annotations

import os


def summary_attributes(report: dict) -> dict:
    attributes = {"testguard.run_id": report.get("run_id", ""), "testguard.decision": report["decision"],
                  "testguard.valid": report["valid"], "testguard.isolated": report["runner"]["isolated"]}
    for partition, counts in report["faults"].items():
        for key in ("total", "detected", "survived", "inconclusive"):
            attributes[f"testguard.{partition}.{key}"] = counts[key]
    for key, value in report.get("approved_change_rejection", {}).items():
        attributes[f"testguard.changes.{key}"] = value
    return attributes


def emit_summary(report: dict) -> str:
    if os.getenv("TESTGUARD_ENABLE_TELEMETRY") != "1":
        return "disabled"
    connection = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    if not connection:
        return "not_configured"
    from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    provider = TracerProvider(resource=Resource.create({"service.name": "TestGuard"}))
    exporter = AzureMonitorTraceExporter(connection_string=connection, disable_offline_storage=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    try:
        with provider.get_tracer("testguard").start_as_current_span("testguard.evaluation", attributes=summary_attributes(report)):
            pass
        return "exported" if provider.force_flush(timeout_millis=5000) else "flush_timed_out"
    finally:
        provider.shutdown()