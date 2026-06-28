from app.modules.audit.models import AuditEvent


# Схема таблицы
def test_audit_event_table() -> None:
    assert AuditEvent.__table__.schema == "audit"
    assert AuditEvent.__tablename__ == "audit_event"
    cols = set(AuditEvent.__table__.columns.keys())
    assert cols == {
        "id", "org_id", "team_id", "actor_role", "actor_id", "actor_name",
        "action", "target_type", "target_id", "meta", "created_at",
    }
    assert list(AuditEvent.__table__.primary_key.columns.keys()) == ["id"]
