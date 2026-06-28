from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PersonnelIn(BaseModel):
    """ВХОД: СОЗДАНИЕ ПЕРСОНАЛА"""

    name: str
    role: str


# Пример использования
# data = PersonnelIn(name="Иванов", role="operator")


class PersonnelOut(BaseModel):
    """ВЫХОД: ДАННЫЕ ПЕРСОНАЛА"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    role: str
    name: str
    access_key: str
    created_at: datetime


# Пример использования
# out = PersonnelOut.model_validate(personnel)


class PersonnelBrief(BaseModel):
    """ВЫХОД: КРАТКО О ПЕРСОНАЛЕ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    name: str


# Пример использования
# brief = PersonnelBrief.model_validate(personnel)


class ParkItemIn(BaseModel):
    """ВХОД: ПОЗИЦИЯ ПАРКА"""

    model_code: str
    quantity: int


# Пример использования
# item = ParkItemIn(model_code="orlan-10", quantity=50)


class ParkItemOut(BaseModel):
    """ВЫХОД: ПОЗИЦИЯ ПАРКА"""

    model_config = ConfigDict(from_attributes=True)

    model_code: str
    quantity: int
    available_qty: int


# Пример использования
# out = ParkItemOut.model_validate(item)


class ParkIn(BaseModel):
    """ВХОД: СОЗДАНИЕ ПАРКА"""

    name: str
    items: list[ParkItemIn]


# Пример использования
# park = ParkIn(name="Север", items=[ParkItemIn(model_code="orlan-10", quantity=50)])


class ParkAvailabilityIn(BaseModel):
    """ВХОД: ДОСТУПНОСТЬ ПАРКА"""

    available: bool


# Пример использования
# data = ParkAvailabilityIn(available=True)


class ParkOut(BaseModel):
    """ВЫХОД: ДАННЫЕ ПАРКА"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    name: str
    available: bool
    items: list[ParkItemOut]


# Пример использования
# out = ParkOut.model_validate(park)


class TeamIn(BaseModel):
    """ВХОД: СОЗДАНИЕ КОМАНДЫ"""

    name: str
    captain_id: str
    operator_ids: list[str]


# Пример использования
# team = TeamIn(name="Альфа", captain_id="per-1", operator_ids=["per-2"])


class TeamOut(BaseModel):
    """ВЫХОД: ДАННЫЕ КОМАНДЫ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    name: str
    captain: PersonnelBrief
    members: list[PersonnelBrief]


# Пример использования
# out = TeamOut.model_validate(team)


class DrawIn(BaseModel):
    """ВХОД: ЗАБОР ДРОНОВ"""

    park_id: str
    model_code: str
    count: int


# Пример использования
# draw = DrawIn(park_id="park-1", model_code="orlan-10", count=5)


class DroneOut(BaseModel):
    """ВЫХОД: ДАННЫЕ ДРОНА"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    model_code: str
    team_id: str | None
    operator_id: str | None
    group_id: str | None
    status: str


# Пример использования
# out = DroneOut.model_validate(drone)


class GroupIn(BaseModel):
    """ВХОД: СОЗДАНИЕ ГРУППЫ"""

    name: str


# Пример использования
# group = GroupIn(name="Звено-1")


class GroupDronesIn(BaseModel):
    """ВХОД: ДРОНЫ В ГРУППУ"""

    drone_ids: list[str]


# Пример использования
# data = GroupDronesIn(drone_ids=["orlan-10-ab12cd"])


class GroupOut(BaseModel):
    """ВЫХОД: ДАННЫЕ ГРУППЫ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    operator_id: str
    team_id: str
    name: str
    drones: list[DroneOut]


# Пример использования
# out = GroupOut.model_validate(group)
