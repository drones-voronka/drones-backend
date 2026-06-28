from app.modules.org.models import (
    Drone,
    Group,
    Organization,
    Park,
    ParkItem,
    Personnel,
    Team,
    TeamMember,
)


# Таблицы в схеме org
def test_tables_in_org_schema() -> None:
    for model in (Organization, Personnel, Team, TeamMember, Park, ParkItem, Drone, Group):
        assert model.__table__.schema == "org"


# Имена таблиц
def test_table_names() -> None:
    assert Organization.__tablename__ == "organization"
    assert Personnel.__tablename__ == "personnel"
    assert Team.__tablename__ == "team"
    assert TeamMember.__table__.name == "team_member"
    assert Park.__tablename__ == "park"
    assert ParkItem.__tablename__ == "park_item"
    assert Drone.__tablename__ == "drone"
    assert Group.__tablename__ == "group"


# Связи материализации
def test_relationships_present() -> None:
    assert "items" in Park.__mapper__.relationships
    assert "drones" in Group.__mapper__.relationships
    assert "members" in Team.__mapper__.relationships
