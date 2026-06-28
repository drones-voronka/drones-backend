from pydantic import BaseModel, ConfigDict


class DroneModelOut(BaseModel):
    """ВЫХОД: МОДЕЛЬ ДРОНА"""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    active: bool
    description: str | None = None
    modules: list[str] = []
    manufacturer: str | None = None
    range_km: int | None = None
    payload_kg: float | None = None


# Пример использования
# out = DroneModelOut.model_validate(drone_model)
