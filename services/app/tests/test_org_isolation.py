import pytest
from sqlalchemy import text

from app.core.db import _sessionmakers


# Изоляция fleet
@pytest.mark.asyncio
async def test_org_role_cannot_read_fleet(postgres_up) -> None:
    async with _sessionmakers["org"]() as session:
        with pytest.raises(Exception):
            await session.execute(text("SELECT * FROM fleet.aircraft"))


# Изоляция catalog
@pytest.mark.asyncio
async def test_org_role_cannot_read_catalog(postgres_up) -> None:
    async with _sessionmakers["org"]() as session:
        with pytest.raises(Exception):
            await session.execute(text("SELECT * FROM catalog.drone_model"))
