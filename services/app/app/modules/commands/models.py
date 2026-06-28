from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class CommandLog(Base):
    """ЖУРНАЛ КОМАНД ОПЕРАТОРА"""

    __tablename__ = "command_log"
    __table_args__ = {"schema": "commands"}

    command_id: Mapped[str] = mapped_column(String, primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String, nullable=False)
    command: Mapped[str] = mapped_column(String, nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String, default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# log = CommandLog(command_id="cmd-1", aircraft_id="uav-1", command="goto", params={})
