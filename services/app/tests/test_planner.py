import numpy as np
from rasterio.transform import Affine

from app.modules.simulation.scene import TileScene
from app.modules.simulation.planner import TerrainPlanner


# Сцена из массива
def _scene(heights: np.ndarray) -> TileScene:
    return TileScene("synthetic", heights, Affine(10, 0, 0, 0, -10, 0), "", 10.0)


# Прямой путь на плоскости
def test_plan_connects_start_and_goal() -> None:
    planner = TerrainPlanner(_scene(np.zeros((20, 20))))
    path = planner.plan((1.0, 1.0), (18.0, 18.0))
    assert path[0] == (1.0, 1.0)
    assert path[-1] == (18.0, 18.0)
    for (r0, c0), (r1, c1) in zip(path, path[1:]):
        assert abs(r1 - r0) <= 1.0 and abs(c1 - c0) <= 1.0


# Огибание стены высот
def test_plan_avoids_high_wall() -> None:
    heights = np.zeros((21, 21))
    heights[0:18, 10] = 1000.0  # стена с разрывом снизу
    planner = TerrainPlanner(_scene(heights), climb_weight=50.0)
    path = planner.plan((10.0, 2.0), (10.0, 18.0))
    assert path, "путь должен существовать"
    assert all(heights[int(r), int(c)] < 1000.0 for r, c in path)


# Стыковка нескольких целей
def test_plan_route_stitches_targets() -> None:
    planner = TerrainPlanner(_scene(np.zeros((20, 20))))
    route = planner.plan_route((1.0, 1.0), [(1.0, 10.0), (10.0, 10.0)])
    assert route[0] == (1.0, 1.0)
    assert route[-1] == (10.0, 10.0)
    assert (1.0, 10.0) in route


# Совпадение старта и цели
def test_plan_same_point() -> None:
    planner = TerrainPlanner(_scene(np.zeros((10, 10))))
    assert planner.plan((5.0, 5.0), (5.0, 5.0)) == [(5.0, 5.0)]
