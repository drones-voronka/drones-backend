from sqlalchemy import ARRAY, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DroneModel(Base):
    """СПРАВОЧНИК МОДЕЛЕЙ ДРОНОВ"""

    __tablename__ = "drone_model"
    __table_args__ = {"schema": "catalog"}

    code: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    modules: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default="{}", default=list
    )
    manufacturer: Mapped[str | None] = mapped_column(String, nullable=True)
    range_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_kg: Mapped[float | None] = mapped_column(Float, nullable=True)


# Пример использования
# model = DroneModel(code="orlan-10", name="Орлан-10", modules=["GNSS"])
