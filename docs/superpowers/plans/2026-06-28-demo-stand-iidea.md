# Демо-стенд «ИИдейные 3.0» — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `docker-compose up` поднимает интерактивный демо-стенд под орг. «ИИдейные 3.0»: оператор ставит точки → дрон строит оптимальный маршрут по рельефу тайла (A\*) → летит, выполняя goto/rtl/stop; часть бортов патрулирует, часть ждёт; у каждого борта видеопоток.

**Architecture:** Чистый `TerrainPlanner` (A\* по сетке высот тайла) подключается к обработке команд `SimManager`. Демо-данные (орг/люди/парк/борты) сеются идемпотентно в `init_db`; полёты 12 бортов `uav-1..12` на 3 тайлах поднимаются стартовой задачей в lifespan. Видео — `services/simulator` крутит 10 mp4 как RTSP по тем же ID.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (async, schema-per-role), numpy, rasterio, asyncio, ffmpeg/mediamtx, Docker Compose, pytest/pytest-asyncio.

## Global Constraints

- Python 3.11, type hints обязательны, стиль PEP 8 + `ruff`.
- **Комментарии (строго):** над каждой функцией/методом — комментарий 1–3 слова по-русски; внутри каждого класса — один UPPERCASE-докстринг 3–5 слов; в конце каждого класса — пример использования. Других комментариев нет.
- **Изоляция схем:** каждый модуль ходит в БД своей ролью (`org`→`org_role`, `fleet`→`fleet_role`); cross-schema FK нет — связи по ID/`model_code`.
- **Alembic ведёт схему.** Сиды только вставляют строки, таблиц не создают.
- **Идемпотентность сидов:** повторный запуск не плодит дубли (upsert / `ON CONFLICT`).
- Координаты симуляции — пространство тайла `(row, col)`; `res_m` из тайла.
- Тесты сидов идут без БД через `_FakeSession` (см. `tests/test_org_seed.py`).

---

## File Structure

| Файл | Ответственность | Действие |
|---|---|---|
| `services/app/app/demo_data.py` | Чистые константы стенда (орг, люди, парк, 12 бортов, тайлы, режимы) | Create |
| `services/app/app/modules/simulation/planner.py` | `TerrainPlanner` — A\* по рельефу | Create |
| `services/app/app/modules/simulation/manager.py` | Планировщик в `command()`; `start_named_flight`, `rearm`, `scene_for` | Modify |
| `services/app/app/modules/simulation/schemas.py` | `FlightCommandAck.route` | Modify |
| `services/app/app/modules/simulation/router.py` | Команда возвращает `route` | Modify |
| `services/app/app/modules/simulation/demo.py` | Бутстрап 12 полётов + патруль-кипер | Create |
| `services/app/app/modules/org/service.py` | `seed_demo` (орг/люди/парк/группы/дроны) | Modify |
| `services/app/app/modules/fleet/service.py` | `seed_demo_aircraft` (12 бортов) | Modify |
| `services/app/app/core/db.py` | `init_db` зовёт демо-сиды | Modify |
| `services/app/app/main.py` | lifespan стартует `run_demo` | Modify |
| `services/simulator/main.py` | 12 бортов, ротация 10 mp4 | Modify |
| `services/simulator/Dockerfile` | `unrar`, без тест-клипа | Modify |
| `services/simulator/entrypoint.sh` | Идемпотентная распаковка `Video.rar` | Create |
| `docker-compose.yml` | Монтаж `data/`, env simulator/mediamtx | Modify |
| `.gitignore` | `data/samples/`, `docs/Video.rar` | Modify |
| `docs/showcase.md` | Креды + сценарий показа | Modify |
| `services/app/tests/test_demo_*.py`, `test_planner.py`, `test_sim_named_flight.py` | Тесты | Create |
| `services/simulator/tests/test_rotation.py` | Тест ротации сэмплов | Create |

---

## Task 1: Константы демо-данных

**Files:**
- Create: `services/app/app/demo_data.py`
- Test: `services/app/tests/test_demo_data.py`

**Interfaces:**
- Produces:
  - `ORG = {"id": "org-iidea", "name": "ИИдейные 3.0", "license_key": "iidea-demo"}`
  - `PERSONNEL: list[dict]` — `{id, role, name, access_key}` (1 captain + 3 operators)
  - `TEAM = {"id": "team-iidea", "name": "Звено Альфа", "captain_id": "cap-iidea"}`
  - `OPERATOR_IDS = ["op-iidea-1", "op-iidea-2", "op-iidea-3"]`
  - `PARK_ITEMS: list[dict]` — `{id, model_code, quantity, available_qty}`
  - `GROUPS: list[dict]` — `{id, operator_id, name}`
  - `DRONES: list[dict]` — `{id, model, operator, group, mode}` где `mode ∈ {"patrol","idle"}`
  - `OPERATOR_TILES: dict[str, str]` — operator_id → имя тайла
  - `PARK_ID = "park-iidea"`

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_demo_data.py
from app import demo_data


# Состав стенда
def test_demo_fleet_shape() -> None:
    assert demo_data.ORG["id"] == "org-iidea"
    assert demo_data.ORG["license_key"] == "iidea-demo"
    operators = [p for p in demo_data.PERSONNEL if p["role"] == "operator"]
    captains = [p for p in demo_data.PERSONNEL if p["role"] == "captain"]
    assert len(operators) == 3
    assert len(captains) == 1
    assert len(demo_data.DRONES) == 12
    ids = [d["id"] for d in demo_data.DRONES]
    assert ids == [f"uav-{i}" for i in range(1, 13)]
    assert len(set(ids)) == 12


# Распределение и режимы
def test_demo_distribution() -> None:
    by_op: dict[str, int] = {}
    for d in demo_data.DRONES:
        by_op[d["operator"]] = by_op.get(d["operator"], 0) + 1
    assert by_op == {"op-iidea-1": 4, "op-iidea-2": 4, "op-iidea-3": 4}
    patrol = [d for d in demo_data.DRONES if d["mode"] == "patrol"]
    idle = [d for d in demo_data.DRONES if d["mode"] == "idle"]
    assert len(patrol) == 6
    assert len(idle) == 6
    assert set(demo_data.OPERATOR_TILES) == set(demo_data.OPERATOR_IDS)
    valid_models = {"orlan-10", "zala-421", "supercam-350"}
    assert all(d["model"] in valid_models for d in demo_data.DRONES)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_demo_data.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.demo_data'`

- [ ] **Step 3: Write the module**

```python
# services/app/app/demo_data.py
ORG: dict = {"id": "org-iidea", "name": "ИИдейные 3.0", "license_key": "iidea-demo"}

PERSONNEL: list[dict] = [
    {"id": "cap-iidea", "role": "captain", "name": "Капитан", "access_key": "iidea-captain"},
    {"id": "op-iidea-1", "role": "operator", "name": "Оператор 1", "access_key": "iidea-op-1"},
    {"id": "op-iidea-2", "role": "operator", "name": "Оператор 2", "access_key": "iidea-op-2"},
    {"id": "op-iidea-3", "role": "operator", "name": "Оператор 3", "access_key": "iidea-op-3"},
]

OPERATOR_IDS: list[str] = ["op-iidea-1", "op-iidea-2", "op-iidea-3"]

TEAM: dict = {"id": "team-iidea", "name": "Звено Альфа", "captain_id": "cap-iidea"}

PARK_ID: str = "park-iidea"

PARK_ITEMS: list[dict] = [
    {"id": "pit-iidea-orlan", "model_code": "orlan-10", "quantity": 10, "available_qty": 4},
    {"id": "pit-iidea-zala", "model_code": "zala-421", "quantity": 6, "available_qty": 3},
    {"id": "pit-iidea-supercam", "model_code": "supercam-350", "quantity": 6, "available_qty": 3},
]

GROUPS: list[dict] = [
    {"id": "grp-iidea-1", "operator_id": "op-iidea-1", "name": "Звено 1"},
    {"id": "grp-iidea-2", "operator_id": "op-iidea-2", "name": "Звено 2"},
    {"id": "grp-iidea-3", "operator_id": "op-iidea-3", "name": "Звено 3"},
]

OPERATOR_TILES: dict = {
    "op-iidea-1": "kavkaz_256_r256c256_std372_mountain",
    "op-iidea-2": "mountain_dem_256_r256c512_std486_mountain",
    "op-iidea-3": "altay_256_r1024c1536_std215_mountain",
}

_MODELS: list[str] = (
    ["orlan-10"] * 6 + ["zala-421"] * 3 + ["supercam-350"] * 3
)


# Сборка парка бортов
def _build_drones() -> list[dict]:
    drones: list[dict] = []
    for idx in range(12):
        op_idx = idx // 4
        operator = OPERATOR_IDS[op_idx]
        group = GROUPS[op_idx]["id"]
        mode = "patrol" if (idx % 4) < 2 else "idle"
        drones.append({
            "id": f"uav-{idx + 1}",
            "model": _MODELS[idx],
            "operator": operator,
            "group": group,
            "mode": mode,
        })
    return drones


DRONES: list[dict] = _build_drones()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_demo_data.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/demo_data.py services/app/tests/test_demo_data.py
git commit -m "feat(demo): константы парка стенда «ИИдейные 3.0»"
```

---

## Task 2: TerrainPlanner — A\* по рельефу

**Files:**
- Create: `services/app/app/modules/simulation/planner.py`
- Test: `services/app/tests/test_planner.py`

**Interfaces:**
- Consumes: `TileScene` (атрибут `.heights: np.ndarray`, `.shape`, `.center`).
- Produces:
  - `class TerrainPlanner(scene: TileScene, climb_weight: float = 4.0, step: int = 1)`
  - `TerrainPlanner.plan(start: tuple[float,float], goal: tuple[float,float]) -> list[tuple[float,float]]`
  - `TerrainPlanner.plan_route(start: tuple[float,float], targets: list[tuple[float,float]]) -> list[tuple[float,float]]`

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_planner.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_planner.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation.planner'`

- [ ] **Step 3: Write the planner**

```python
# services/app/app/modules/simulation/planner.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_planner.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/simulation/planner.py services/app/tests/test_planner.py
git commit -m "feat(sim): TerrainPlanner — A* по рельефу тайла"
```

---

## Task 3: Планировщик в команды симуляции

**Files:**
- Modify: `services/app/app/modules/simulation/manager.py:230-242` (метод `command`)
- Modify: `services/app/app/modules/simulation/manager.py:16` (импорт `GnssLoss`, `TerrainPlanner`)
- Modify: `services/app/app/modules/simulation/schemas.py:67-72` (`FlightCommandAck.route`)
- Modify: `services/app/app/modules/simulation/router.py:41-43` (вернуть `route`)
- Test: `services/app/tests/test_sim_command_route.py`

**Interfaces:**
- Consumes: `TerrainPlanner.plan_route` (Task 2); `MockDrone.scene`, `.position`, `.home`, `.set_waypoints`.
- Produces:
  - `SimManager.command(drone_id: str, cmd: CommandIn) -> list[list[float]]` — построенный маршрут `[[row, col], ...]` (пусто для `stop`/неизвестного борта).
  - `FlightCommandAck.route: list[list[float]]`

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_sim_command_route.py
import numpy as np
import pytest
from rasterio.transform import Affine

from app.modules.simulation.manager import SimManager
from app.modules.simulation.scene import TileScene
from app.modules.simulation.drone import MockDrone
from app.modules.simulation.schemas import CommandIn, WaypointIn


# Сцена-плоскость
def _scene() -> TileScene:
    return TileScene("flat", np.zeros((40, 40)), Affine(10, 0, 0, 0, -10, 0), "", 10.0)


# Борт в менеджере
def _put_drone(manager: SimManager, drone_id: str) -> MockDrone:
    scene = _scene()
    drone = MockDrone(drone_id, scene, (5.0, 5.0), 20.0, 1000.0)
    manager._drones[drone_id] = drone
    return drone


# goto строит маршрут
async def test_command_goto_returns_route(tmp_path) -> None:
    manager = SimManager(tmp_path)
    drone = _put_drone(manager, "uav-1")
    route = await manager.command(
        "uav-1", CommandIn(type="goto", waypoints=[WaypointIn(row=30, col=30)])
    )
    assert route[0] == [5.0, 5.0]
    assert route[-1] == [30.0, 30.0]
    assert drone._waypoints[-1] == (30.0, 30.0)


# rtl ведёт домой
async def test_command_rtl_routes_home(tmp_path) -> None:
    manager = SimManager(tmp_path)
    drone = _put_drone(manager, "uav-1")
    drone.row, drone.col = 30.0, 30.0
    route = await manager.command("uav-1", CommandIn(type="rtl"))
    assert route[-1] == [5.0, 5.0]


# stop без маршрута
async def test_command_stop_empty(tmp_path) -> None:
    manager = SimManager(tmp_path)
    _put_drone(manager, "uav-1")
    assert await manager.command("uav-1", CommandIn(type="stop")) == []


# неизвестный борт
async def test_command_unknown_drone(tmp_path) -> None:
    manager = SimManager(tmp_path)
    assert await manager.command("nope", CommandIn(type="goto", waypoints=[WaypointIn(row=1, col=1)])) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_sim_command_route.py -v`
Expected: FAIL — `command` возвращает `None`, не список (AssertionError на `route[0]`).

- [ ] **Step 3: Update imports in manager.py**

Replace line 16:

```python
from app.modules.simulation.schemas import CommandIn, FlightStartIn, SwarmStartIn, WaypointIn
```

with:

```python
from app.modules.simulation.planner import TerrainPlanner
from app.modules.simulation.schemas import CommandIn, FlightStartIn, GnssLoss, SwarmStartIn, WaypointIn
```

- [ ] **Step 4: Rewrite `command` in manager.py (lines 230-242)**

```python
    # Команда борту
    async def command(self, drone_id: str, cmd: CommandIn) -> list[list[float]]:
        if cmd.type == "stop":
            await self.stop(drone_id)
            return []
        drone = self._drones.get(drone_id)
        if drone is None:
            return []
        if cmd.type == "rtl":
            targets = [drone.home]
        else:
            targets = [(w.row, w.col) for w in cmd.waypoints]
        if not targets:
            return []
        planner = TerrainPlanner(drone.scene)
        route = await asyncio.to_thread(planner.plan_route, drone.position, targets)
        drone.set_waypoints(route)
        return [[round(r, 2), round(c, 2)] for r, c in route]
```

- [ ] **Step 5: Add `route` to FlightCommandAck (schemas.py lines 67-75)**

```python
class FlightCommandAck(BaseModel):
    """ОТВЕТ: КОМАНДА ПРИНЯТА"""

    status: str
    drone_id: str
    route: list[list[float]] = []


# Пример использования
# ack = FlightCommandAck(status="ok", drone_id="uav-1", route=[[5.0, 5.0], [6.0, 6.0]])
```

- [ ] **Step 6: Return route in router.py (lines 35-43)**

```python
# Команда борту
@router.post(
    "/flights/{drone_id}/command",
    response_model=FlightCommandAck,
    summary="Команда: goto/rtl/stop",
)
async def command(drone_id: str, cmd: CommandIn) -> dict:
    route = await sim_manager.command(drone_id, cmd)
    return {"status": "ok", "drone_id": drone_id, "route": route}
```

- [ ] **Step 7: Run tests**

Run: `cd services/app && uv run pytest tests/test_sim_command_route.py tests/test_sim_router.py -v`
Expected: PASS (new 4 pass; existing sim_router unaffected)

- [ ] **Step 8: Commit**

```bash
git add services/app/app/modules/simulation/manager.py services/app/app/modules/simulation/schemas.py services/app/app/modules/simulation/router.py services/app/tests/test_sim_command_route.py
git commit -m "feat(sim): goto/rtl строят оптимальный маршрут по рельефу"
```

---

## Task 4: Именованный полёт с группой + пере-арм

**Files:**
- Modify: `services/app/app/modules/simulation/manager.py` (методы `start_named_flight`, `rearm`, `scene_for`)
- Test: `services/app/tests/test_sim_named_flight.py`

**Interfaces:**
- Consumes: существующие `SimManager._scene`, `_supervise`, `_run`, `_ensure_broadcaster`; `MockDrone`; `TrnSolver`.
- Produces:
  - `SimManager.scene_for(tile: str) -> TileScene`
  - `SimManager.start_named_flight(drone_id, tile, waypoints, *, group="", speed=22.0, baro_alt=None, gnss_loss=None, noise_m=2.0, start=None) -> None`
  - `SimManager.rearm(drone_id: str, waypoints: list[tuple[float,float]]) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_sim_named_flight.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_sim_named_flight.py -v`
Expected: FAIL — `AttributeError: 'SimManager' object has no attribute 'start_named_flight'`

- [ ] **Step 3: Add methods to SimManager**

Insert after the `start_swarm` method (after line 187), before `_snapshot`:

```python
    # Сцена по имени
    def scene_for(self, tile: str) -> TileScene:
        return self._scene(tile)

    # Старт именованного борта
    async def start_named_flight(
        self,
        drone_id: str,
        tile: str,
        waypoints: list[tuple[float, float]],
        *,
        group: str = "",
        speed: float = 22.0,
        baro_alt: float | None = None,
        gnss_loss: GnssLoss | None = None,
        noise_m: float = 2.0,
        start: tuple[float, float] | None = None,
    ) -> None:
        await self.stop(drone_id)
        self._ensure_broadcaster()
        scene = self._scene(tile)
        baro = self._baro(scene, baro_alt)
        start_pos = start if start is not None else scene.center
        drone = MockDrone(drone_id, scene, start_pos, speed, baro, noise_m=noise_m)
        drone.set_waypoints(waypoints)
        step_cells = speed * (1.0 / self.tick_hz) / scene.res_m
        solver = TrnSolver(scene.heights, n_offsets=self.n_offsets, step=step_cells)
        loss = gnss_loss if gnss_loss is not None else GnssLoss(from_s=1e9, to_s=1e9)
        flight = FlightStartIn(
            drone_id=drone_id, tile=tile,
            waypoints=[WaypointIn(row=r, col=c) for r, c in waypoints],
            speed=speed, baro_alt=baro_alt, gnss_loss=loss, noise_m=noise_m,
        )
        self._swarm_ids.add(drone_id)
        self._groups[drone_id] = group
        self._drones[drone_id] = drone
        self.queue_for(drone_id)
        self._runners[drone_id] = asyncio.create_task(
            self._supervise(drone_id, lambda d=drone, sc=scene, sl=solver, fl=flight: self._run(d, sc, sl, fl))
        )
        swarm_drones_active.set(len(self._swarm_ids))

    # Пере-арм борта
    def rearm(self, drone_id: str, waypoints: list[tuple[float, float]]) -> bool:
        drone = self._drones.get(drone_id)
        if drone is None or not drone.arrived:
            return False
        drone.set_waypoints(waypoints)
        return True
```

- [ ] **Step 4: Run tests**

Run: `cd services/app && uv run pytest tests/test_sim_named_flight.py tests/test_swarm_manager.py -v`
Expected: PASS (new 2 pass; swarm_manager unaffected)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/simulation/manager.py services/app/tests/test_sim_named_flight.py
git commit -m "feat(sim): start_named_flight + rearm для демо-парка"
```

---

## Task 5: Бутстрап демо-полётов + патруль-кипер

**Files:**
- Create: `services/app/app/modules/simulation/demo.py`
- Test: `services/app/tests/test_demo_bootstrap.py`

**Interfaces:**
- Consumes: `app.demo_data` (Task 1); `SimManager.scene_for`, `.start_named_flight`, `.rearm`; `TerrainPlanner` (Task 2); `TileScene.shape`, `.center`.
- Produces:
  - `DEMO_GNSS_LOSS: GnssLoss`
  - `patrol_anchors(scene) -> list[tuple[float,float]]`
  - `async bootstrap_demo(manager, *, planner_cls=TerrainPlanner) -> dict[str, list]`
  - `async run_demo(manager, *, planner_cls=TerrainPlanner, interval=2.0) -> None`

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_demo_bootstrap.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_demo_bootstrap.py -v`
Expected: FAIL — `AttributeError: module 'app.modules.simulation.demo' has no attribute 'bootstrap_demo'`

- [ ] **Step 3: Write the bootstrap module**

```python
# services/app/app/modules/simulation/demo.py
from __future__ import annotations

import asyncio
import logging

from app import demo_data
from app.modules.simulation.planner import TerrainPlanner
from app.modules.simulation.scene import TileScene
from app.modules.simulation.schemas import GnssLoss

logger = logging.getLogger(__name__)

DEMO_GNSS_LOSS: GnssLoss = GnssLoss(from_s=30.0, to_s=90.0)


# Якоря патруля
def patrol_anchors(scene: TileScene) -> list[tuple[float, float]]:
    rows, cols = scene.shape
    pts = [
        (0.25 * rows, 0.25 * cols),
        (0.25 * rows, 0.75 * cols),
        (0.75 * rows, 0.75 * cols),
        (0.75 * rows, 0.25 * cols),
    ]
    return [*pts, pts[0]]


# Бутстрап демо-парка
async def bootstrap_demo(manager, *, planner_cls=TerrainPlanner) -> dict[str, list]:
    patrol_routes: dict[str, list] = {}
    for drone in demo_data.DRONES:
        tile = demo_data.OPERATOR_TILES[drone["operator"]]
        try:
            scene = manager.scene_for(tile)
        except FileNotFoundError:
            logger.warning("демо: тайл не найден %s", tile)
            continue
        start = scene.center
        if drone["mode"] == "patrol":
            planner = planner_cls(scene)
            route = await asyncio.to_thread(planner.plan_route, start, patrol_anchors(scene))
            await manager.start_named_flight(
                drone["id"], tile, route, group=drone["operator"],
                gnss_loss=DEMO_GNSS_LOSS, start=start,
            )
            patrol_routes[drone["id"]] = route
        else:
            await manager.start_named_flight(
                drone["id"], tile, [], group=drone["operator"], start=start,
            )
    return patrol_routes


# Цикл стенда
async def run_demo(manager, *, planner_cls=TerrainPlanner, interval: float = 2.0) -> None:
    routes = await bootstrap_demo(manager, planner_cls=planner_cls)
    while True:
        await asyncio.sleep(interval)
        for drone_id, route in routes.items():
            manager.rearm(drone_id, list(route))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_demo_bootstrap.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/simulation/demo.py services/app/tests/test_demo_bootstrap.py
git commit -m "feat(sim): бутстрап демо-парка с патрулём и пере-армом"
```

---

## Task 6: Сид орг/людей/парка/дронов

**Files:**
- Modify: `services/app/app/modules/org/service.py` (функция `seed_demo`)
- Test: `services/app/tests/test_demo_seed_org.py`

**Interfaces:**
- Consumes: `app.demo_data`; ORM `Organization, Personnel, Team, team_member, Park, ParkItem, Group, Drone`.
- Produces: `async seed_demo(session: AsyncSession) -> None` — идемпотентная вставка стенда (`ON CONFLICT DO NOTHING`).

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_demo_seed_org.py
from sqlalchemy.dialects import postgresql

from app.modules.org import service


# Запись statements без БД
class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# Сид вставляет все сущности
async def test_seed_demo_inserts() -> None:
    session = _FakeSession()
    await service.seed_demo(session)
    # 1 орг + 4 чел + 1 команда + 3 членства + 1 парк + 3 позиции + 3 группы + 12 дронов = 28
    assert len(session.executed) == 28
    assert session.committed is True


# Сид идемпотентен (upsert)
async def test_seed_demo_idempotent() -> None:
    session = _FakeSession()
    await service.seed_demo(session)
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_demo_seed_org.py -v`
Expected: FAIL — `AttributeError: module 'app.modules.org.service' has no attribute 'seed_demo'`

- [ ] **Step 3: Add `seed_demo` to org/service.py**

Add import at top of file (after existing imports):

```python
from app import demo_data
```

Add at the end of the file:

```python
# Засев демо-стенда
async def seed_demo(session: AsyncSession) -> None:
    org = demo_data.ORG
    await session.execute(
        insert(Organization).values(**org).on_conflict_do_nothing(index_elements=["id"])
    )
    for person in demo_data.PERSONNEL:
        await session.execute(
            insert(Personnel)
            .values(org_id=org["id"], **person)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.execute(
        insert(Team)
        .values(id=demo_data.TEAM["id"], org_id=org["id"], name=demo_data.TEAM["name"],
                captain_id=demo_data.TEAM["captain_id"])
        .on_conflict_do_nothing(index_elements=["id"])
    )
    for operator_id in demo_data.OPERATOR_IDS:
        await session.execute(
            insert(team_member)
            .values(team_id=demo_data.TEAM["id"], personnel_id=operator_id)
            .on_conflict_do_nothing()
        )
    await session.execute(
        insert(Park)
        .values(id=demo_data.PARK_ID, org_id=org["id"], name="Парк ИИдейные", available=True)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    for item in demo_data.PARK_ITEMS:
        await session.execute(
            insert(ParkItem)
            .values(park_id=demo_data.PARK_ID, **item)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    for group in demo_data.GROUPS:
        await session.execute(
            insert(Group)
            .values(team_id=demo_data.TEAM["id"], **group)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    for drone in demo_data.DRONES:
        await session.execute(
            insert(Drone)
            .values(id=drone["id"], org_id=org["id"], park_id=demo_data.PARK_ID,
                    model_code=drone["model"], team_id=demo_data.TEAM["id"],
                    operator_id=drone["operator"], group_id=drone["group"], status="idle")
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.commit()
```

- [ ] **Step 4: Run tests**

Run: `cd services/app && uv run pytest tests/test_demo_seed_org.py tests/test_org_seed.py -v`
Expected: PASS (new 2 pass; existing org_seed unaffected)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/org/service.py services/app/tests/test_demo_seed_org.py
git commit -m "feat(org): идемпотентный сид демо-стенда (люди/парк/дроны)"
```

---

## Task 7: Сид бортов в fleet

**Files:**
- Modify: `services/app/app/modules/fleet/service.py` (функция `seed_demo_aircraft`)
- Test: `services/app/tests/test_demo_seed_fleet.py`

**Interfaces:**
- Consumes: `app.demo_data.DRONES`; ORM `Aircraft`.
- Produces: `async seed_demo_aircraft(session: AsyncSession) -> None` — 12 бортов, `ON CONFLICT DO NOTHING`.

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_demo_seed_fleet.py
from sqlalchemy.dialects import postgresql

from app.modules.fleet import service


# Запись statements без БД
class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# 12 бортов вставлены
async def test_seed_aircraft_count() -> None:
    session = _FakeSession()
    await service.seed_demo_aircraft(session)
    assert len(session.executed) == 12
    assert session.committed is True
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_demo_seed_fleet.py -v`
Expected: FAIL — `AttributeError: module 'app.modules.fleet.service' has no attribute 'seed_demo_aircraft'`

- [ ] **Step 3: Add `seed_demo_aircraft` to fleet/service.py**

Add imports at top (mirror existing style — check current imports first; add what's missing):

```python
from sqlalchemy.dialects.postgresql import insert

from app import demo_data
from app.modules.fleet.models import Aircraft
```

Add at end of file:

```python
# Засев демо-бортов
async def seed_demo_aircraft(session: AsyncSession) -> None:
    for idx, drone in enumerate(demo_data.DRONES):
        nav = "TRN" if idx % 2 else "GNSS"
        await session.execute(
            insert(Aircraft)
            .values(id=drone["id"], name=f"Борт {idx + 1}", model=drone["model"],
                    status="active", nav_source=nav)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    await session.commit()
```

- [ ] **Step 4: Run tests**

Run: `cd services/app && uv run pytest tests/test_demo_seed_fleet.py tests/test_fleet_service.py -v`
Expected: PASS (new 1 pass; existing fleet_service unaffected)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/fleet/service.py services/app/tests/test_demo_seed_fleet.py
git commit -m "feat(fleet): сид 12 демо-бортов стенда"
```

---

## Task 8: Подключить сиды и автозапуск полётов

**Files:**
- Modify: `services/app/app/core/db.py:64-72` (`init_db`)
- Modify: `services/app/app/main.py:53-82` (lifespan)
- Test: `services/app/tests/test_demo_wiring.py`

**Interfaces:**
- Consumes: `org.service.seed_demo`, `fleet.service.seed_demo_aircraft`, `simulation.demo.run_demo`, `simulation.router.sim_manager`.
- Produces: при старте — сид + фоновая задача `run_demo`; при остановке — отмена задачи перед `sim_manager.stop_all()`.

- [ ] **Step 1: Write the failing test**

```python
# services/app/tests/test_demo_wiring.py
import inspect

from app.core import db
from app import main


# init_db зовёт демо-сиды
def test_init_db_seeds_demo() -> None:
    src = inspect.getsource(db.init_db)
    assert "seed_demo" in src
    assert "seed_demo_aircraft" in src


# lifespan запускает демо-цикл
def test_lifespan_runs_demo() -> None:
    src = inspect.getsource(main.lifespan)
    assert "run_demo" in src
    assert "demo_task" in src
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_demo_wiring.py -v`
Expected: FAIL — `assert 'seed_demo' in src` (строки нет)

- [ ] **Step 3: Update `init_db` in db.py (lines 64-72)**

```python
# Стартовый сид
async def init_db() -> None:
    from app.modules.catalog.service import seed_models
    from app.modules.fleet.service import seed_demo_aircraft
    from app.modules.org.service import seed_demo, seed_orgs

    async with _sessionmakers["catalog"]() as session:
        await seed_models(session)
    async with _sessionmakers["org"]() as session:
        await seed_orgs(session)
        await seed_demo(session)
    async with _sessionmakers["fleet"]() as session:
        await seed_demo_aircraft(session)
```

- [ ] **Step 4: Update lifespan in main.py**

Add import near other simulation imports (after line 31):

```python
from app.modules.simulation.demo import run_demo
```

In `lifespan`, after `telemetry_task = asyncio.create_task(consume_solved())` (line 67) add:

```python
    demo_task = asyncio.create_task(run_demo(sim_manager))
```

In the shutdown half (after `yield`), before `await sim_manager.stop_all()` (line 76) add:

```python
    demo_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await demo_task
```

- [ ] **Step 5: Run tests**

Run: `cd services/app && uv run pytest tests/test_demo_wiring.py tests/test_db_init.py tests/test_smoke.py -v`
Expected: PASS (new 2 pass; db_init and smoke unaffected)

- [ ] **Step 6: Commit**

```bash
git add services/app/app/core/db.py services/app/app/main.py services/app/tests/test_demo_wiring.py
git commit -m "feat(app): автосид стенда + автозапуск демо-полётов в lifespan"
```

---

## Task 9: Видео — ротация 10 mp4 в simulator

**Files:**
- Modify: `services/simulator/main.py:11,16,38-65`
- Test: `services/simulator/tests/test_rotation.py`

**Interfaces:**
- Produces:
  - `sample_for(index: int, samples: list[str]) -> str` — ротация `samples[index % len(samples)]`
  - `list_samples(samples_dir: str) -> list[str]` — отсортированный список mp4 (фоллбэк на `RTSP_SAMPLE`)
- Consumes: env `FLEET_SIZE`, `RTSP_SAMPLES_DIR`, `RTSP_SAMPLE`.

- [ ] **Step 1: Write the failing test**

```python
# services/simulator/tests/test_rotation.py
from main import sample_for


# Ротация по индексу
def test_sample_rotation() -> None:
    samples = [f"/samples/{i:02d}.mp4" for i in range(1, 11)]
    assert sample_for(0, samples) == "/samples/01.mp4"
    assert sample_for(9, samples) == "/samples/10.mp4"
    assert sample_for(10, samples) == "/samples/01.mp4"
    assert sample_for(11, samples) == "/samples/02.mp4"


# Пустой список безопасен
def test_sample_empty() -> None:
    assert sample_for(0, []) == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/simulator && uv run pytest tests/test_rotation.py -v`
Expected: FAIL — `ImportError: cannot import name 'sample_for' from 'main'`

- [ ] **Step 3: Edit services/simulator/main.py**

Change env block (lines 11, 16) — bump fleet default and add samples dir:

```python
FLEET_SIZE = int(os.environ.get("FLEET_SIZE", "12"))
```

Replace line 16:

```python
RTSP_SAMPLE = os.environ.get("RTSP_SAMPLE", "/samples/clip.mp4")
RTSP_SAMPLES_DIR = os.environ.get("RTSP_SAMPLES_DIR", "/samples")
```

Add helper functions (after env block, before `fly`):

```python
# Выбор сэмпла
def sample_for(index: int, samples: list[str]) -> str:
    if not samples:
        return ""
    return samples[index % len(samples)]


# Список сэмплов
def list_samples(samples_dir: str) -> list[str]:
    found = sorted(glob.glob(os.path.join(samples_dir, "*.mp4")))
    return found or ([RTSP_SAMPLE] if RTSP_SAMPLE else [])
```

Add `import glob` at the top with the other imports.

Replace `push_rtsp` and `main` (lines 46-65):

```python
# Поток камеры борта
async def push_rtsp(aircraft_id: str, sample: str) -> None:
    if not RTSP_BASE or not sample:
        return
    while True:
        proc = await asyncio.create_subprocess_exec(*build_rtsp_cmd(aircraft_id, RTSP_BASE, sample))
        await proc.wait()
        await asyncio.sleep(2)


# Запуск роя
async def main() -> None:
    samples = list_samples(RTSP_SAMPLES_DIR)
    tracks = [
        Track(f"uav-{i + 1}", 61.0 + i * 0.05, 69.0 + i * 0.05, 90.0, 40.0)
        for i in range(FLEET_SIZE)
    ]
    print(f"[simulator] {FLEET_SIZE} бортов → {INGESTION_WS_URL}; сэмплов: {len(samples)}", flush=True)
    tasks = [fly(track) for track in tracks]
    tasks += [push_rtsp(track.aircraft_id, sample_for(i, samples)) for i, track in enumerate(tracks)]
    await asyncio.gather(*tasks)
```

> Note: `Track` ID теперь `uav-1..12` (1-индексация) — совпадает с парком/бортами стенда.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/simulator && uv run pytest tests/test_rotation.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add services/simulator/main.py services/simulator/tests/test_rotation.py
git commit -m "feat(simulator): 12 бортов uav-1..12, ротация 10 видео-сэмплов"
```

---

## Task 10: Распаковка видео + инфраструктура автостарта

**Files:**
- Create: `services/simulator/entrypoint.sh`
- Modify: `services/simulator/Dockerfile`
- Modify: `docker-compose.yml` (app volume, simulator env/volumes, mediamtx env)
- Modify: `.gitignore`

**Interfaces:** инфраструктурная задача — проверяется ручным прогоном стека (Task 12).

- [ ] **Step 1: Add ignores**

Append to `.gitignore`:

```
data/samples/
docs/Video.rar
```

- [ ] **Step 2: Create simulator entrypoint (idempotent unrar)**

```bash
# services/simulator/entrypoint.sh
#!/bin/sh
set -e

SAMPLES_DIR="${RTSP_SAMPLES_DIR:-/samples}"
ARCHIVE="/videos/Video.rar"

mkdir -p "$SAMPLES_DIR"
if [ -f "$ARCHIVE" ] && [ -z "$(ls -A "$SAMPLES_DIR"/*.mp4 2>/dev/null)" ]; then
  echo "[simulator] распаковка $ARCHIVE → $SAMPLES_DIR"
  unrar x -o+ "$ARCHIVE" "$SAMPLES_DIR/"
fi

exec uv run python main.py
```

- [ ] **Step 3: Update simulator Dockerfile**

Replace the `RUN mkdir -p /samples && ffmpeg ...` block and the `CMD` line:

```dockerfile
# Python 3.11 + uv
FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg unrar-free ca-certificates && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /samples

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync

COPY . .
RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]
```

> If `unrar-free` fails on the archive (RAR5), switch package to `unar` and command to `unar -o "$SAMPLES_DIR" "$ARCHIVE"` in entrypoint. Verify in Task 12.

- [ ] **Step 4: Mount data into app (docker-compose.yml, app service ~line 60)**

Add a `volumes` block to the `app` service (after `environment`, before `ports`):

```yaml
    volumes:
      - ./data:/app/data:ro
```

- [ ] **Step 5: Update simulator service (docker-compose.yml lines 140-154)**

```yaml
    environment:
      INGESTION_WS_URL: ws://ingestion:8080/ws
      FLEET_SIZE: "12"
      TICK_HZ: "2"
      GNSS_LOSS_START: "15"
      GNSS_LOSS_END: "35"
      RTSP_BASE: rtsp://mediamtx:8554
      RTSP_SAMPLES_DIR: /samples
    volumes:
      - ./data/samples:/samples
      - ./docs:/videos:ro
```

- [ ] **Step 6: Point mediamtx scope to the demo org/team (docker-compose.yml lines 248-249)**

```yaml
      MEDIA_DEFAULT_ORG: ${MEDIA_DEFAULT_ORG:-org-iidea}
      MEDIA_DEFAULT_TEAM: ${MEDIA_DEFAULT_TEAM:-team-iidea}
```

- [ ] **Step 7: Validate compose syntax**

Run: `docker compose config >/dev/null && echo OK`
Expected: `OK`

- [ ] **Step 8: Commit**

```bash
git add services/simulator/entrypoint.sh services/simulator/Dockerfile docker-compose.yml .gitignore
git commit -m "feat(infra): автораспаковка видео, монтаж data/, scope mediamtx на стенд"
```

---

## Task 11: Showcase-документация

**Files:**
- Modify: `docs/showcase.md`

**Interfaces:** документация — без тестов.

- [ ] **Step 1: Append demo section to docs/showcase.md**

Add a section (preserve existing content above it):

````markdown
## Демо-стенд «ИИдейные 3.0»

Поднимается автоматически: `docker-compose up`. Всё под одной организацией.

### Доступы (вход по `X-Access-Key`)

| Роль | ID | Ключ |
|---|---|---|
| Организация | org-iidea | `iidea-demo` |
| Капитан | cap-iidea | `iidea-captain` |
| Оператор 1 | op-iidea-1 | `iidea-op-1` |
| Оператор 2 | op-iidea-2 | `iidea-op-2` |
| Оператор 3 | op-iidea-3 | `iidea-op-3` |

### Карта борт → оператор → тайл → видео

| Борты | Оператор | Тайл | Видео |
|---|---|---|---|
| uav-1..4 | Оператор 1 | kavkaz_256_r256c256_std372_mountain | `/media/live/uav-1..4` |
| uav-5..8 | Оператор 2 | mountain_dem_256_r256c512_std486_mountain | `/media/live/uav-5..8` |
| uav-9..12 | Оператор 3 | altay_256_r1024c1536_std215_mountain | `/media/live/uav-9..12` |

По 2 борта на оператора патрулируют, по 2 ждут постановки миссии.

### Сценарий показа

1. Открой `http://localhost:8000/docs` (Swagger) и `http://localhost:8000/ws-docs` (WS-консоль).
2. Подключись к `WS /simulation/swarm/ws` — кадр `swarm` со всеми бортами на тайлах.
3. Поставь миссию: `POST /simulation/flights/uav-3/command` с
   `{"type": "goto", "waypoints": [{"row": 40, "col": 200}]}` — ответ содержит
   `route` (оптимальный путь по рельефу), борт летит, огибая горы.
4. Верни домой: `{"type": "rtl"}`. Останови: `{"type": "stop"}`.
5. Видео борта: `GET /media/live/uav-3` → WHEP/HLS URL.
6. Grafana — nav-error, GNSS-loss, борты онлайн (живой пайплайн телеметрии).

### URL-ы

- API/Swagger: `http://localhost:8000/docs`
- WS-консоль: `http://localhost:8000/ws-docs`
- Видео (WHEP): `http://localhost:18889/live/uav-1/whep`
- Видео (HLS): `http://localhost:18888/live/uav-1/index.m3u8`
- Grafana: `http://localhost:3000`
````

- [ ] **Step 2: Commit**

```bash
git add docs/showcase.md
git commit -m "docs(showcase): креды и сценарий демо-стенда «ИИдейные 3.0»"
```

---

## Task 12: Сборка и ручная проверка стенда

**Files:** нет правок — приёмочный прогон (критерий «работает»).

- [ ] **Step 1: Full app test suite**

Run: `cd services/app && uv run pytest -q`
Expected: все тесты зелёные (включая новые demo/planner/named_flight).

- [ ] **Step 2: Lint**

Run: `cd services/app && uv run ruff check app/`
Expected: `All checks passed!` (поправить замечания, если есть).

- [ ] **Step 3: Extract videos locally (one-time, ~1 ГБ)**

Run: `mkdir -p data/samples && unrar x -o+ docs/Video.rar data/samples/ && ls data/samples/*.mp4 | wc -l`
Expected: `10`
> Если `unrar` не установлен на хосте — это не блокер: распаковку сделает контейнер simulator (Task 10). Шаг — для локальной проверки.

- [ ] **Step 4: Bring up the stack**

Run: `docker compose up -d --build`
Then: `docker compose ps`
Expected: `app`, `simulator`, `mediamtx`, `postgres`, `worker`, `ingestion` — healthy/running.

- [ ] **Step 5: Verify seed**

Run: `curl -s http://localhost:8000/fleet/aircraft | python -c "import sys,json; print(len(json.load(sys.stdin)))"`
Expected: `12`

- [ ] **Step 6: Verify live mission planning**

Run:
```bash
curl -s -X POST http://localhost:8000/simulation/flights/uav-3/command \
  -H "Content-Type: application/json" \
  -d '{"type":"goto","waypoints":[{"row":40,"col":200}]}'
```
Expected: JSON с непустым `"route"` (список `[row,col]`).

- [ ] **Step 7: Verify swarm WS shows the fleet**

Run (needs `websocat` or a short python ws client):
```bash
python - <<'PY'
import asyncio, json, websockets
async def main():
    async with websockets.connect("ws://localhost:8000/simulation/swarm/ws") as ws:
        msg = json.loads(await ws.recv())
        print("drones:", len(msg.get("drones", [])))
asyncio.run(main())
PY
```
Expected: `drones: 12` (или близко — борты появляются по мере первого тика).

- [ ] **Step 8: Verify video stream URL**

Run: `curl -s http://localhost:8000/media/live/uav-3`
Expected: JSON с `whep`/`hls` URL для `live/uav-3`.

- [ ] **Step 9: Commit any fixes found during verification**

```bash
git add -A
git commit -m "fix(demo): правки по итогам ручной проверки стенда"
```

---

## Self-Review

**Spec coverage:**
- §3 Орг/люди → Task 1 (данные) + Task 6 (сид). ✓
- §4 Парк/12 бортов → Task 1 + Task 6 (org.drone) + Task 7 (fleet.aircraft). ✓
- §5 Карты операторов (3 тайла) → Task 1 (`OPERATOR_TILES`) + Task 5. ✓
- §6 TerrainPlanner A\* → Task 2; подключение к командам → Task 3. ✓
- §7 Автозапуск смешанный (патруль/idle) → Task 5 (`bootstrap_demo`/`run_demo`) + Task 8 (lifespan). ✓
- §8 Видео 12/10 + автораспаковка → Task 9 + Task 10. ✓
- §9 Боевой пайплайн жив → Task 9 (simulator.fly сохранён) + Task 10 (data mount). ✓
- §10 Граница мока → документирована в спеке; код целиком на беке (Tasks 1-10). ✓
- §11 Showcase → Task 11. ✓
- §12 Тесты → Tasks 1-9; ручная приёмка → Task 12. ✓
- §14 Риск «нет тайлов в контейнере» → Task 10 Step 4 (`./data:/app/data:ro`). ✓

**Placeholder scan:** код приведён целиком в каждом шаге; «route around wall», «handle edge cases» отсутствуют. ✓

**Type consistency:**
- `command(...) -> list[list[float]]` (Task 3) ↔ `FlightCommandAck.route: list[list[float]]` (Task 3) ↔ router возвращает `route` (Task 3). ✓
- `start_named_flight(...)` сигнатура (Task 4) ↔ вызовы в `bootstrap_demo` (Task 5) — совпадают (`group`, `gnss_loss`, `start`). ✓
- `demo_data.DRONES[*]` ключи `{id, model, operator, group, mode}` (Task 1) ↔ используются в Task 5/6/7. ✓
- `sample_for(index, samples)` (Task 9) ↔ тест Task 9. ✓
