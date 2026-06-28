import pytest

from app.main import app
from app.modules.audit.models import AuditEvent
from app.modules.audit.router import get_session
from app.modules.org.deps import Actor, current_actor


@pytest.fixture
def as_actor():
    def _set(actor: Actor):
        app.dependency_overrides[current_actor] = lambda: actor
    yield _set
    app.dependency_overrides.pop(current_actor, None)


# Оператор не имеет доступа к журналу
async def test_operator_forbidden(client, as_actor) -> None:
    as_actor(Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1"))
    resp = await client.get("/audit")
    assert resp.status_code == 403


# Событие не найдено
async def test_get_audit_missing_404(client, as_actor) -> None:
    as_actor(Actor(role="org", org_id="org-mchs"))

    class _FakeSession:
        async def get(self, _model, _id):
            return None

    app.dependency_overrides[get_session] = lambda: _FakeSession()
    try:
        resp = await client.get("/audit/нет")
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.pop(get_session, None)


# Событие вне скоупа
async def test_get_audit_out_of_scope_404(client, as_actor) -> None:
    as_actor(Actor(role="org", org_id="org-mchs"))

    evt = AuditEvent(
        id="evt-test-001",
        org_id="org-OTHER",
        team_id=None,
        actor_role="operator",
        actor_id="per-1",
        actor_name="Тестов",
        action="drone.claim",
        target_type="drone",
        target_id="orlan-10-aa11bb",
        meta={},
    )

    class _FakeSession:
        async def get(self, _model, _id):
            return evt

    app.dependency_overrides[get_session] = lambda: _FakeSession()
    try:
        resp = await client.get("/audit/evt-test-001")
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.pop(get_session, None)
