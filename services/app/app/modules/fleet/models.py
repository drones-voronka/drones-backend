from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Aircraft(Base):
    """МОДЕЛЬ ВОЗДУШНОГО СУДНА"""

    __tablename__ = "aircraft"
    __table_args__ = {"schema": "fleet"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    model: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="idle")
    nav_source: Mapped[str] = mapped_column(String, default="GNSS")
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# uav = Aircraft(id="uav-1", name="Борт-1", model="orlan-10")
