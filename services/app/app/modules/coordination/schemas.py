from pydantic import BaseModel


class TaskIn(BaseModel):
    """ВХОД: ЗАДАЧА АППАРАТУ"""

    aircraft_id: str
    objective: str


# Пример использования
# data = TaskIn(aircraft_id="uav-1", objective="доставка груза в точку X")


class TaskOut(BaseModel):
    """ВЫХОД: ЗАДАЧА РОЯ"""

    id: str
    aircraft_id: str
    objective: str
    status: str


# Пример использования
# out = TaskOut(id="task-1", aircraft_id="uav-1", objective="доставка", status="assigned")
