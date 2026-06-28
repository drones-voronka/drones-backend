from typing import Literal

from pydantic import BaseModel, Field, model_validator


class WaypointIn(BaseModel):
    """ТОЧКА МАРШРУТА В ТАЙЛЕ"""

    row: float
    col: float


# Пример использования
# wp = WaypointIn(row=128.0, col=64.0)


class GnssLoss(BaseModel):
    """ОКНО ПОТЕРИ GNSS"""

    from_s: float = Field(..., ge=0, description="Начало потери, сек от старта")
    to_s: float = Field(..., ge=0, description="Конец потери, сек от старта")


# Пример использования
# loss = GnssLoss(from_s=5.0, to_s=20.0)


class FlightStartIn(BaseModel):
    """ВХОД: СТАРТ ПОЛЁТА"""

    drone_id: str
    tile: str
    waypoints: list[WaypointIn]
    speed: float = Field(default=30.0, gt=0, description="Путевая скорость, м/с")
    baro_alt: float | None = Field(default=None, description="Барометрическая высота, м")
    gnss_loss: GnssLoss
    noise_m: float = Field(default=2.0, ge=0, description="Шум радиовысотомера, м")


# Пример использования
# data = FlightStartIn(drone_id="uav-1", tile="kavkaz_256_r0c0_std420_mountain",
#                      waypoints=[WaypointIn(row=10, col=10)], gnss_loss=GnssLoss(from_s=5, to_s=20))


class CommandIn(BaseModel):
    """ВХОД: КОМАНДА БОРТУ"""

    type: Literal["goto", "rtl", "stop"]
    waypoints: list[WaypointIn] = []
    gnss_loss: GnssLoss | None = Field(
        default=None, description="Окно потери GNSS относительно момента команды, сек"
    )


# Пример использования
# cmd = CommandIn(type="goto", waypoints=[WaypointIn(row=40, col=200)],
#                 gnss_loss=GnssLoss(from_s=3, to_s=60))


class FlightAck(BaseModel):
    """ОТВЕТ: СТАРТ ПОЛЁТА"""

    status: str
    drone_id: str


# Пример использования
# ack = FlightAck(status="started", drone_id="uav-1")


class FlightCommandAck(BaseModel):
    """ОТВЕТ: КОМАНДА ПРИНЯТА"""

    status: str
    drone_id: str
    route: list[list[float]] = []


# Пример использования
# ack = FlightCommandAck(status="ok", drone_id="uav-1", route=[[5.0, 5.0], [6.0, 6.0]])


class TileOut(BaseModel):
    """ВЫХОД: ДОСТУПНЫЙ ТАЙЛ"""

    name: str
    size: int
    category: str
    std: float


# Пример использования
# out = TileOut(name="kavkaz_256_r0c0_std420_mountain", size=256, category="mountain", std=420.0)


class FormationSpec(BaseModel):
    """СТРОЙ ЗВЕНА РОЯ"""

    kind: Literal["line", "wedge", "grid"] = "line"
    count: int = Field(..., ge=1, le=30, description="Бортов в звене")
    spacing_m: float = Field(default=80.0, gt=0, description="Интервал строя, м")


# Пример использования
# spec = FormationSpec(kind="wedge", count=8, spacing_m=80.0)


class GroupSpec(BaseModel):
    """ЗВЕНО РОЯ НА ТАЙЛЕ"""

    group_id: str
    tile: str
    formation: FormationSpec
    leader_waypoints: list[WaypointIn] = Field(..., min_length=1)
    speed: float = Field(default=30.0, gt=0, description="Путевая скорость, м/с")
    baro_alt: float | None = Field(default=None, description="Барометрическая высота, м")
    gnss_loss: GnssLoss
    noise_m: float = Field(default=2.0, ge=0, description="Шум радиовысотомера, м")
    drone_id_prefix: str


# Пример использования
# g = GroupSpec(group_id="grp-1", tile="kavkaz_256_r0c0_std420_mountain",
#               formation=FormationSpec(count=8), leader_waypoints=[WaypointIn(row=10, col=10)],
#               gnss_loss=GnssLoss(from_s=5, to_s=20), drone_id_prefix="alpha")


class SwarmStartIn(BaseModel):
    """ВХОД: СТАРТ РОЯ"""

    groups: list[GroupSpec] = Field(..., min_length=1)

    # Лимит роя
    @model_validator(mode="after")
    def _cap_total(self) -> "SwarmStartIn":
        total = sum(g.formation.count for g in self.groups)
        if total > 30:
            raise ValueError("рой не более 30 бортов")
        prefixes = [g.drone_id_prefix for g in self.groups]
        if len(prefixes) != len(set(prefixes)):
            raise ValueError("дублирующийся drone_id_prefix")
        return self


# Пример использования
# sw = SwarmStartIn(groups=[GroupSpec(...), GroupSpec(...)])


class SwarmError(BaseModel):
    """ОШИБКА ЗВЕНА РОЯ"""

    group_id: str
    error: str


# Пример использования
# err = SwarmError(group_id="grp-1", error="неизвестный тайл")


class SwarmAck(BaseModel):
    """ОТВЕТ: СТАРТ РОЯ"""

    started: list[str] = Field(default_factory=list, description="ID запущенных бортов")
    errors: list[SwarmError] = Field(default_factory=list, description="Ошибки по звеньям")
    groups: dict[str, str] = Field(default_factory=dict, description="drone_id → group_id")


# Пример использования
# ack = SwarmAck(started=["alpha-1"], errors=[], groups={"alpha-1": "grp-1"})
