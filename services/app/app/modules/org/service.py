import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import demo_data
from app.core.metrics import org_drones_assigned_total, org_parks_available_total, org_personnel_total
from app.modules.catalog import service as catalog_service
from app.modules.org.deps import Actor
from app.modules.org.models import Drone, Group, Organization, Park, ParkItem, Personnel, Team, team_member
from app.modules.org.schemas import DrawIn, GroupIn, ParkIn, PersonnelIn, TeamIn


# Резолв актора
async def resolve_actor(session: AsyncSession, key: str) -> Actor | None:
    org = (
        await session.execute(select(Organization).where(Organization.license_key == key))
    ).scalar_one_or_none()
    if org is not None:
        return Actor(role="org", org_id=org.id)

    person = (
        await session.execute(select(Personnel).where(Personnel.access_key == key))
    ).scalar_one_or_none()
    if person is None:
        return None

    team_id = await _team_of(session, person)
    return Actor(
        role=person.role,
        org_id=person.org_id,
        personnel_id=person.id,
        team_id=team_id,
        actor_name=person.name,
    )


# Команда актора
async def _team_of(session: AsyncSession, person: Personnel) -> str | None:
    if person.role == "captain":
        team = (
            await session.execute(select(Team).where(Team.captain_id == person.id))
        ).scalar_one_or_none()
        return team.id if team is not None else None
    row = (
        await session.execute(
            select(team_member.c.team_id).where(team_member.c.personnel_id == person.id)
        )
    ).scalar_one_or_none()
    return row


SEED_ORGS: list[dict] = [
    {"id": "org-mchs", "name": "МЧС России", "license_key": "demo-key-mchs"},
    {"id": "org-rosgvardia", "name": "Росгвардия", "license_key": "demo-key-rosgvardia"},
    {"id": "org-lesokhrana", "name": "Авиалесоохрана", "license_key": "demo-key-lesokhrana"},
    {"id": "org-mvd", "name": "МВД России", "license_key": "demo-key-mvd"},
    {"id": "org-geoscan", "name": "Геоскан", "license_key": "demo-key-geoscan"},
    {"id": "org-transneft", "name": "Транснефть", "license_key": "demo-key-transneft"},
]


# Засев организаций
async def seed_orgs(session: AsyncSession) -> None:
    for org in SEED_ORGS:
        stmt = insert(Organization).values(**org)
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={"name": stmt.excluded.name, "license_key": stmt.excluded.license_key},
        )
        await session.execute(stmt)
    await session.commit()


class UnsupportedModel(Exception):
    """МОДЕЛЬ НЕ ПОДДЕРЖИВАЕТСЯ"""


# Пример использования
# raise UnsupportedModel("mavic-3")


# Создание персонала
async def create_personnel(session: AsyncSession, org_id: str, payload: PersonnelIn) -> Personnel:
    person = Personnel(
        id=f"per-{uuid.uuid4().hex[:8]}",
        org_id=org_id,
        role=payload.role,
        name=payload.name,
        access_key=secrets.token_urlsafe(24),
    )
    session.add(person)
    await session.commit()
    await session.refresh(person)
    return person


# Список персонала
async def list_personnel(
    session: AsyncSession, org_id: str, role: str | None, available: bool | None
) -> list[Personnel]:
    stmt = select(Personnel).where(Personnel.org_id == org_id)
    if role is not None:
        stmt = stmt.where(Personnel.role == role)
    people = list((await session.execute(stmt)).scalars().all())
    for role_name in ("captain", "operator"):
        org_personnel_total.labels(org=org_id, role=role_name).set(
            sum(1 for p in people if p.role == role_name)
        )
    if available is None:
        return people
    busy = set(
        (
            await session.execute(
                select(team_member.c.personnel_id)
                .join(Team, Team.id == team_member.c.team_id)
                .where(Team.org_id == org_id)
            )
        ).scalars().all()
    )
    if available:
        return [p for p in people if p.id not in busy]
    return [p for p in people if p.id in busy]


# Создание парка
async def create_park(
    session: AsyncSession, catalog_session: AsyncSession, org_id: str, payload: ParkIn
) -> Park:
    for item in payload.items:
        if not await catalog_service.is_supported(catalog_session, item.model_code):
            raise UnsupportedModel(item.model_code)
    park = Park(id=f"park-{uuid.uuid4().hex[:8]}", org_id=org_id, name=payload.name, available=False)
    park.items = [
        ParkItem(
            id=f"pit-{uuid.uuid4().hex[:8]}",
            model_code=item.model_code,
            quantity=item.quantity,
            available_qty=item.quantity,
        )
        for item in payload.items
    ]
    session.add(park)
    await session.commit()
    await session.refresh(park)
    return park


# Список парков
async def list_parks(session: AsyncSession, org_id: str, available: bool | None) -> list[Park]:
    stmt = select(Park).where(Park.org_id == org_id)
    if available is not None:
        stmt = stmt.where(Park.available == available)
    parks = list((await session.execute(stmt)).scalars().all())
    org_parks_available_total.labels(org=org_id).set(sum(1 for p in parks if p.available))
    return parks


# Доступность парка
async def set_park_availability(
    session: AsyncSession, org_id: str, park_id: str, available: bool
) -> Park | None:
    park = await session.get(Park, park_id)
    if park is None or park.org_id != org_id:
        return None
    park.available = available
    await session.commit()
    await session.refresh(park)
    return park


# Список команд
async def list_teams(session: AsyncSession, org_id: str) -> list[Team]:
    return list(
        (await session.execute(select(Team).where(Team.org_id == org_id))).scalars().all()
    )


# Создание команды
async def create_team(session: AsyncSession, org_id: str, payload: TeamIn) -> Team:
    team = Team(
        id=f"team-{uuid.uuid4().hex[:8]}",
        org_id=org_id,
        name=payload.name,
        captain_id=payload.captain_id,
    )
    operators = (
        await session.execute(
            select(Personnel).where(
                Personnel.id.in_(payload.operator_ids), Personnel.org_id == org_id
            )
        )
    ).scalars().all()
    team.members = list(operators)
    session.add(team)
    await session.commit()
    await session.refresh(team)
    return team


class ParkUnavailable(Exception):
    """ПАРК НЕДОСТУПЕН КОМАНДЕ"""


# Пример использования
# raise ParkUnavailable("park-1")


class InsufficientStock(Exception):
    """НЕХВАТКА ДРОНОВ В ПАРКЕ"""


# Пример использования
# raise InsufficientStock("orlan-10")


# Забор дронов капитаном
async def draw_drones(session: AsyncSession, actor: Actor, payload: DrawIn) -> list[Drone]:
    if actor.team_id is None:
        raise ParkUnavailable(payload.park_id)
    park = await session.get(Park, payload.park_id)
    if park is None or park.org_id != actor.org_id:
        raise ParkUnavailable(payload.park_id)
    if not park.available:
        raise ParkUnavailable(payload.park_id)
    item = next((i for i in park.items if i.model_code == payload.model_code), None)
    if item is None or item.available_qty < payload.count:
        raise InsufficientStock(payload.model_code)
    drones = [
        Drone(
            id=f"{payload.model_code}-{uuid.uuid4().hex[:6]}",
            org_id=actor.org_id,
            park_id=park.id,
            model_code=payload.model_code,
            team_id=actor.team_id,
            status="idle",
        )
        for _ in range(payload.count)
    ]
    for drone in drones:
        session.add(drone)
    item.available_qty -= payload.count
    await session.commit()
    return drones


# Дроны команды
async def list_team_drones(session: AsyncSession, team_id: str | None) -> list[Drone]:
    if team_id is None:
        return []
    return list(
        (await session.execute(select(Drone).where(Drone.team_id == team_id))).scalars().all()
    )


# Список дронов оператора
async def list_drones(session: AsyncSession, actor: Actor, scope: str) -> list[Drone]:
    if scope == "mine":
        stmt = select(Drone).where(Drone.operator_id == actor.personnel_id)
        drones = list((await session.execute(stmt)).scalars().all())
        org_drones_assigned_total.labels(org=actor.org_id).set(len(drones))
        return drones
    if actor.team_id is None:
        return []
    stmt = select(Drone).where(
        Drone.team_id == actor.team_id, Drone.operator_id.is_(None)
    )
    drones = list((await session.execute(stmt)).scalars().all())
    return drones


# Закрепление дрона
async def claim_drone(session: AsyncSession, actor: Actor, drone_id: str) -> Drone | None:
    drone = await session.get(Drone, drone_id)
    if drone is None or drone.team_id != actor.team_id or drone.operator_id is not None:
        return None
    drone.operator_id = actor.personnel_id
    await session.commit()
    await session.refresh(drone)
    return drone


# Создание группы
async def create_group(session: AsyncSession, actor: Actor, payload: GroupIn) -> Group:
    group = Group(
        id=f"grp-{uuid.uuid4().hex[:8]}",
        operator_id=actor.personnel_id,
        team_id=actor.team_id,
        name=payload.name,
    )
    session.add(group)
    await session.commit()
    await session.refresh(group)
    return group


# Добавление дронов в группу
async def add_group_drones(
    session: AsyncSession, actor: Actor, group_id: str, drone_ids: list[str]
) -> Group | None:
    group = await session.get(Group, group_id)
    if group is None or group.operator_id != actor.personnel_id:
        return None
    drones = (
        await session.execute(select(Drone).where(Drone.id.in_(drone_ids)))
    ).scalars().all()
    for drone in drones:
        if drone.operator_id == actor.personnel_id and drone.team_id == group.team_id:
            drone.group_id = group_id
    await session.commit()
    await session.refresh(group)
    return group


# Список групп оператора
async def list_groups(session: AsyncSession, actor: Actor) -> list[Group]:
    return list(
        (
            await session.execute(select(Group).where(Group.operator_id == actor.personnel_id))
        ).scalars().all()
    )


# Засев демо-стенда
async def seed_demo(session: AsyncSession) -> None:
    org = demo_data.ORG
    await session.execute(
        insert(Organization).values(**org).on_conflict_do_nothing(index_elements=["id"])
    )
    for person in demo_data.PERSONNEL:
        await session.execute(
            insert(Personnel)
            .values(org_id=org["id"], **person)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.execute(
        insert(Team)
        .values(id=demo_data.TEAM["id"], org_id=org["id"], name=demo_data.TEAM["name"],
                captain_id=demo_data.TEAM["captain_id"])
        .on_conflict_do_nothing(index_elements=["id"])
    )
    for operator_id in demo_data.OPERATOR_IDS:
        await session.execute(
            insert(team_member)
            .values(team_id=demo_data.TEAM["id"], personnel_id=operator_id)
            .on_conflict_do_nothing()
        )
    await session.execute(
        insert(Park)
        .values(id=demo_data.PARK_ID, org_id=org["id"], name="Парк ИИдейные", available=True)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    for item in demo_data.PARK_ITEMS:
        await session.execute(
            insert(ParkItem)
            .values(park_id=demo_data.PARK_ID, **item)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    for group in demo_data.GROUPS:
        await session.execute(
            insert(Group)
            .values(team_id=demo_data.TEAM["id"], **group)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    for drone in demo_data.DRONES:
        await session.execute(
            insert(Drone)
            .values(id=drone["id"], org_id=org["id"], park_id=demo_data.PARK_ID,
                    model_code=drone["model"], team_id=demo_data.TEAM["id"],
                    operator_id=drone["operator"], group_id=drone["group"], status="idle")
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.commit()
