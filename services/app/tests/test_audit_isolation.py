import pytest
from sqlalchemy import text

from app.core.db import _sessionmakers


# Изоляция org
@pytest.mark.asyncio
async def test_audit_role_cannot_read_org(postgres_up) -> None:
    async with _sessionmakers["audit"]() as session:
        with pytest.raises(Exception):
            await session.execute(text("SELECT * FROM org.personnel"))
