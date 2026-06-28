import pytest

from app.modules.audit.models import AuditEvent
from app.modules.audit import service
from app.modules.org.deps import Actor


# Short-circuit: капитан без команды — пустой список без запроса к БД
async def test_list_events_captain_no_team_returns_empty() -> None:
    class _BoomSession:
        async def execute(self, *_a, **_kw):
            raise AssertionError("execute не должен вызываться")

    result = await service.list_events(
        _BoomSession(),  # type: ignore[arg-type]
        Actor(role="captain", org_id="o", personnel_id="c", team_id=None),
    )
    assert result == []


# Short-circuit: капитан без команды — None без проверки события
async def test_get_event_captain_no_team_returns_none() -> None:
    evt = AuditEvent(
        id="evt-x",
        org_id="o",
        team_id="team-X",
        actor_role="operator",
        actor_id="per-1",
        actor_name="Тест",
        action="drone.claim",
        target_type="drone",
        target_id="d-1",
        meta={},
    )

    class _FakeSession:
        async def get(self, _model, _id):
            return evt

    result = await service.get_event(
        _FakeSession(),  # type: ignore[arg-type]
        Actor(role="captain", org_id="o", personnel_id="c", team_id=None),
        "evt-x",
    )
    assert result is None


# Орг видит весь контур, капитан — только операторов своей команды
@pytest.mark.asyncio
async def test_list_events_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers
    from app.modules.audit import service
    from app.modules.audit.models import AuditEvent

    async with _sessionmakers["audit"]() as session:
        session.add_all([
            AuditEvent(id="evt-scope-cap", org_id="org-scope", team_id="team-1", actor_role="captain",
                       actor_id="cap-1", actor_name="Кэп", action="team.draw_drones", target_type="team", target_id="team-1", meta={}),
            AuditEvent(id="evt-scope-op1", org_id="org-scope", team_id="team-1", actor_role="operator",
                       actor_id="op-1", actor_name="Опер1", action="drone.claim", target_type="drone", target_id="d-1", meta={}),
            AuditEvent(id="evt-scope-op2", org_id="org-scope", team_id="team-2", actor_role="operator",
                       actor_id="op-2", actor_name="Опер2", action="drone.claim", target_type="drone", target_id="d-2", meta={}),
        ])
        await session.commit()

    async with _sessionmakers["audit"]() as session:
        org_view = await service.list_events(session, Actor(role="org", org_id="org-scope"))
        cap_view = await service.list_events(session, Actor(role="captain", org_id="org-scope", personnel_id="cap-1", team_id="team-1"))

    org_ids = {e.id for e in org_view}
    cap_ids = {e.id for e in cap_view}
    assert {"evt-scope-cap", "evt-scope-op1", "evt-scope-op2"} <= org_ids
    assert cap_ids == {"evt-scope-op1"}
