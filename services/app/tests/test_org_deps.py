import pytest
from fastapi import HTTPException

from app.modules.org import service
from app.modules.org.deps import Actor, require_captain, require_operator, require_org


# Гейт org пропускает org
def test_require_org_ok() -> None:
    actor = Actor(role="org", org_id="org-1")
    assert require_org(actor) is actor


# Гейт org отклоняет капитана
def test_require_org_forbids_captain() -> None:
    actor = Actor(role="captain", org_id="org-1", personnel_id="per-1")
    with pytest.raises(HTTPException) as exc:
        require_org(actor)
    assert exc.value.status_code == 403


# Гейт капитана отклоняет оператора
def test_require_captain_forbids_operator() -> None:
    actor = Actor(role="operator", org_id="org-1", personnel_id="per-2")
    with pytest.raises(HTTPException) as exc:
        require_captain(actor)
    assert exc.value.status_code == 403


# Гейт оператора пропускает оператора
def test_require_operator_ok() -> None:
    actor = Actor(role="operator", org_id="org-1", personnel_id="per-2", team_id="team-1")
    assert require_operator(actor) is actor


# Имя актора в дата-классе
def test_actor_has_name_field() -> None:
    from app.modules.org.deps import Actor

    a = Actor(role="operator", org_id="o", personnel_id="p", team_id="t", actor_name="Иванов")
    assert a.actor_name == "Иванов"
    assert Actor(role="org", org_id="o").actor_name is None


# Резолв по неизвестному ключу → None
async def test_resolve_unknown_key() -> None:
    class _Result:
        def scalar_one_or_none(self):
            return None

    class _Session:
        async def execute(self, _stmt):
            return _Result()

    assert await service.resolve_actor(_Session(), "нет-такого") is None
