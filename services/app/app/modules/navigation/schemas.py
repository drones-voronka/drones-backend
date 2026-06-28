from pydantic import BaseModel, Field


class TelemetryIn(BaseModel):
    """ВХОД: ТЕЛЕМЕТРИЯ БОРТА"""

    aircraft_id: str
    baro_alt: float = Field(..., description="Барометрическая высота, м (над уровнем моря)")
    radar_alt: float = Field(..., description="Радиовысотомер: высота над рельефом, м")
    heading_imu: float = Field(..., description="Курс по ИНС/магнитометру, градусы")
    speed_imu: float = Field(..., description="Путевая скорость по ИНС, м/с")
    gnss_available: bool = Field(default=False, description="Доступна ли спутниковая навигация")


# Пример использования
# t = TelemetryIn(aircraft_id="uav-1", baro_alt=1200, radar_alt=300, heading_imu=90, speed_imu=40)


class NavSolution(BaseModel):
    """ВЫХОД: НАВИГАЦИОННОЕ РЕШЕНИЕ"""

    aircraft_id: str
    lat: float
    lon: float
    speed: float
    heading: float
    source: str
    confidence: float = Field(..., ge=0, le=1, description="Уверенность решения [0..1]")


# Пример использования
# sol = NavSolution(aircraft_id="uav-1", lat=61.0, lon=69.0, speed=40, heading=90, source="TRN", confidence=0.7)


class RelocalizeIn(BaseModel):
    """ВХОД: ПРОФИЛЬ ДЛЯ РЕЛОКАЛИЗАЦИИ"""

    profile: list[float] = Field(..., description="Профиль рельефа под аппаратом")
    k: int = Field(default=5, ge=1, le=50, description="Сколько кандидатов вернуть")


# Пример использования
# data = RelocalizeIn(profile=[120.0, 121.5, ...], k=5)


class Candidate(BaseModel):
    """ВЫХОД: КАНДИДАТ ПОЗИЦИИ"""

    lat: float
    lon: float
    score: float


# Пример использования
# c = Candidate(lat=61.0, lon=69.0, score=0.92)


class DEMBounds(BaseModel):
    """ГРАНИЦЫ РЕЛЬЕФА"""

    west: float
    south: float
    east: float
    north: float


# Пример использования
# b = DEMBounds(west=0.0, south=0.0, east=1.0, north=1.0)


class DEMGrid(BaseModel):
    """СЕТКА ВЫСОТ РЕЛЬЕФА"""

    heights: list[list[float | None]] = Field(..., description="Высоты, м; None — nodata")
    rows: int = Field(..., ge=1, description="Число строк сетки")
    cols: int = Field(..., ge=1, description="Число столбцов сетки")
    bounds: DEMBounds = Field(..., description="Географические границы")
    z_min: float = Field(..., description="Минимальная высота, м")
    z_max: float = Field(..., description="Максимальная высота, м")


# Пример использования
# g = DEMGrid(heights=[[1.0, 2.0]], rows=1, cols=2, bounds=b, z_min=1.0, z_max=2.0)
