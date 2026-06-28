from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Иванов")


# Сбой записи не бросает наружу
async def test_record_best_effort_swallows(monkeypatch) -> None:
    from app.core.metrics import audit_emit_failures_total, audit_events_total
    from app.modules.audit import service

    def _boom(_module):
        raise RuntimeError("db down")

    monkeypatch.setattr(service, "session_scope", _boom)
    before_failures = audit_emit_failures_total._value.get()
    before_success = audit_events_total.labels(action="drone.claim", actor_role="operator")._value.get()
    await service.record(_ACTOR, "drone.claim", "drone", "d-1")
    assert audit_emit_failures_total._value.get() == before_failures + 1
    assert audit_events_total.labels(action="drone.claim", actor_role="operator")._value.get() == before_success


# Запись попадает в БД
async def test_record_persists(postgres_up) -> None:
    from sqlalchemy import select

    from app.core.db import _sessionmakers
    from app.modules.audit import service
    from app.modules.audit.models import AuditEvent

    await service.record(_ACTOR, "drone.claim", "drone", "d-rec-test", {"k": "v"})
    async with _sessionmakers["audit"]() as session:
        rows = (
            await session.execute(
                select(AuditEvent).where(AuditEvent.target_id == "d-rec-test")
            )
        ).scalars().all()
    assert any(r.actor_name == "Иванов" and r.action == "drone.claim" and r.meta == {"k": "v"} for r in rows)
