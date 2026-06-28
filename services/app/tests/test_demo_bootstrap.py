import numpy as np
from rasterio.transform import Affine

from app.modules.simulation.scene import TileScene
from app.modules.simulation import demo


# Заглушка планировщика
class _FakePlanner:
    def __init__(self, scene, **_):
        self.scene = scene

    def plan_route(self, start, targets):
        return [start, *targets]


# Заглушка менеджера
class _FakeManager:
    def __init__(self):
        self.started: list[dict] = []

    def scene_for(self, tile):
        return TileScene(tile, np.zeros((20, 20)), Affine(10, 0, 0, 0, -10, 0), "", 10.0)

    async def start_named_flight(self, drone_id, tile, waypoints, **kw):
        self.started.append({"id": drone_id, "tile": tile, "wp": waypoints, "group": kw.get("group")})

    def rearm(self, drone_id, waypoints):
        return True


# Бутстрап поднимает 12 бортов
async def test_bootstrap_starts_twelve() -> None:
    mgr = _FakeManager()
    routes = await demo.bootstrap_demo(mgr, planner_cls=_FakePlanner)
    assert len(mgr.started) == 12
    patrol = [s for s in mgr.started if s["wp"]]
    idle = [s for s in mgr.started if not s["wp"]]
    assert len(patrol) == 6
    assert len(idle) == 6
    assert len(routes) == 6
    groups = {s["group"] for s in mgr.started}
    assert groups == {"op-iidea-1", "op-iidea-2", "op-iidea-3"}


# Якоря патруля внутри сетки
def test_patrol_anchors_in_bounds() -> None:
    scene = TileScene("t", np.zeros((100, 80)), Affine(10, 0, 0, 0, -10, 0), "", 10.0)
    anchors = demo.patrol_anchors(scene)
    assert anchors[0] == anchors[-1]
    assert all(0 <= r < 100 and 0 <= c < 80 for r, c in anchors)
