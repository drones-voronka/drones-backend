from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AuditEvent(Base):
    """ЖУРНАЛ ДЕЙСТВИЙ ПЕРСОНАЛА"""

    __tablename__ = "audit_event"
    __table_args__ = (
        Index("ix_audit_event_org_created", "org_id", "created_at"),
        Index("ix_audit_event_team_created", "team_id", "created_at"),
        {"schema": "audit"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, nullable=False)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    actor_role: Mapped[str] = mapped_column(String, nullable=False)
    actor_id: Mapped[str] = mapped_column(String, nullable=False)
    actor_name: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    target_type: Mapped[str] = mapped_column(String, nullable=False)
    target_id: Mapped[str] = mapped_column(String, nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# evt = AuditEvent(id="evt-ab12cd34", org_id="org-mchs", team_id="team-1",
#                  actor_role="operator", actor_id="per-2", actor_name="Иванов",
#                  action="drone.claim", target_type="drone", target_id="orlan-10-aa11bb")
