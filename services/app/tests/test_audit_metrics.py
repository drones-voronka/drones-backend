from app.core.metrics import audit_emit_failures_total, audit_events_total


# Метрики аудита существуют
def test_audit_metrics_exist() -> None:
    audit_events_total.labels(action="drone.claim", actor_role="operator").inc(0)
    audit_emit_failures_total.inc(0)
