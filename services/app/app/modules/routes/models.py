from datetime import datetime

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Route(Base):
    """МОДЕЛЬ МАРШРУТА МИССИИ"""

    __tablename__ = "route"
    __table_args__ = {"schema": "routes"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    waypoints: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# route = Route(id="route-1", aircraft_id="uav-1", name="Доставка", waypoints=[[61.0, 69.0, 1200]])
