from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditEventOut(BaseModel):
    """СОБЫТИЕ АУДИТА НАРУЖУ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    team_id: str | None
    actor_role: str
    actor_id: str
    actor_name: str
    action: str
    target_type: str
    target_id: str
    meta: dict
    created_at: datetime


# Пример использования
# out = AuditEventOut.model_validate(event_row)
