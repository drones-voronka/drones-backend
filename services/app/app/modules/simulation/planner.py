from __future__ import annotations

import heapq
import math

import numpy as np

from app.modules.simulation.scene import TileScene

_NEIGHBORS: list[tuple[int, int]] = [
    (-1, 0), (1, 0), (0, -1), (0, 1),
    (-1, -1), (-1, 1), (1, -1), (1, 1),
]


class TerrainPlanner:
    """ПОИСК ПУТИ ПО РЕЛЬЕФУ"""

    def __init__(self, scene: TileScene, climb_weight: float = 4.0, step: int = 1) -> None:
        heights = np.asarray(scene.heights, dtype=float)
        fill = float(np.nanmax(heights)) if np.isnan(heights).any() else 0.0
        self.heights = np.nan_to_num(heights, nan=fill)
        self.rows, self.cols = self.heights.shape
        self.climb_weight = climb_weight
        self.step = max(1, step)

    # В пределах сетки
    def _clamp(self, point: tuple[float, float]) -> tuple[int, int]:
        r = min(max(int(round(point[0])), 0), self.rows - 1)
        c = min(max(int(round(point[1])), 0), self.cols - 1)
        return (r, c)

    # Цена перехода
    def _cost(self, r0: int, c0: int, r1: int, c1: int) -> float:
        dist = math.hypot(r1 - r0, c1 - c0)
        climb = max(0.0, float(self.heights[r1, c1] - self.heights[r0, c0]))
        return dist + self.climb_weight * climb

    # Эвристика
    def _heur(self, r: int, c: int, gr: int, gc: int) -> float:
        return math.hypot(gr - r, gc - c)

    # Маршрут A*
    def plan(self, start: tuple[float, float], goal: tuple[float, float]) -> list[tuple[float, float]]:
        s = self._clamp(start)
        g = self._clamp(goal)
        if s == g:
            return [(float(g[0]), float(g[1]))]
        open_heap: list[tuple[float, tuple[int, int]]] = [(0.0, s)]
        came: dict[tuple[int, int], tuple[int, int] | None] = {s: None}
        gscore: dict[tuple[int, int], float] = {s: 0.0}
        while open_heap:
            _, cur = heapq.heappop(open_heap)
            if cur == g:
                break
            for dr, dc in _NEIGHBORS:
                nr, nc = cur[0] + dr * self.step, cur[1] + dc * self.step
                if not (0 <= nr < self.rows and 0 <= nc < self.cols):
                    continue
                tentative = gscore[cur] + self._cost(cur[0], cur[1], nr, nc)
                nb = (nr, nc)
                if tentative < gscore.get(nb, math.inf):
                    gscore[nb] = tentative
                    came[nb] = cur
                    heapq.heappush(open_heap, (tentative + self._heur(nr, nc, g[0], g[1]), nb))
        if g not in came:
            return []
        path: list[tuple[float, float]] = []
        node: tuple[int, int] | None = g
        while node is not None:
            path.append((float(node[0]), float(node[1])))
            node = came[node]
        path.reverse()
        return path

    # Маршрут через цели
    def plan_route(
        self, start: tuple[float, float], targets: list[tuple[float, float]]
    ) -> list[tuple[float, float]]:
        route: list[tuple[float, float]] = []
        cur = start
        for target in targets:
            segment = self.plan(cur, target)
            if not segment:
                continue
            route.extend(segment[1:] if route else segment)
            cur = target
        return route


# Пример использования
# planner = TerrainPlanner(scene, climb_weight=4.0)
# route = planner.plan_route(scene.center, [(40.0, 200.0), (180.0, 60.0)])
