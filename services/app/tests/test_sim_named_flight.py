import asyncio

import numpy as np
import pytest
from rasterio.transform import Affine

from app.modules.simulation.manager import SimManager
from app.modules.simulation.scene import TileScene


# Подмена загрузки сцены
@pytest.fixture
def manager(tmp_path, monkeypatch) -> SimManager:
    m = SimManager(tmp_path, tick_hz=20.0)
    scene = TileScene("t", np.zeros((30, 30)), Affine(10, 0, 0, 0, -10, 0), "", 10.0)
    monkeypatch.setattr(m, "_scene", lambda tile: scene)
    return m


# Полёт виден в кадре с группой
async def test_named_flight_tagged(manager: SimManager) -> None:
    await manager.start_named_flight("uav-1", "t", [(20.0, 20.0)], group="op-iidea-1")
    await asyncio.sleep(0.1)
    frame = manager._snapshot()
    ids = {d["id"]: d["g"] for d in frame["drones"]}
    assert ids.get("uav-1") == "op-iidea-1"
    await manager.stop_all()


# Пере-арм после прибытия
async def test_rearm_when_arrived(manager: SimManager) -> None:
    await manager.start_named_flight("uav-2", "t", [], group="op-iidea-1", start=(15.0, 15.0))
    await asyncio.sleep(0.1)
    assert manager._drones["uav-2"].arrived is True
    assert manager.rearm("uav-2", [(25.0, 25.0)]) is True
    assert manager._drones["uav-2"].arrived is False
    assert manager.rearm("nope", [(1.0, 1.0)]) is False
    await manager.stop_all()
