# Swarm Simulation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Расширить демо-симуляцию TRN с одного борта до роя 10-30 дронов, разбитого на звенья (тайл + формация), с агрегированным оптимизированным WS-стримом.

**Architecture:** Поверх существующего `SimManager` (asyncio-таск на борт). Звенья поднимают N мок-бортов в формации над своим тайлом. Единый цикл `_run` дооснащается last-write-wins реестром состояний, семафором на тяжёлый `solve` и focus-гейтингом heatmap; один broadcaster-таск коалесит состояния всех бортов в один кадр и рассылает на все swarm-WS. Корреляционное ядро `TrnSolver` не меняется.

**Tech Stack:** Python 3.11, FastAPI, asyncio, NumPy, rasterio, Pydantic v2, prometheus_client, pytest (+ pytest-asyncio).

## Global Constraints

- Стиль строго по `CLAUDE.md`: над каждой функцией/методом комментарий 1-3 слова (рус.); в каждом классе один UPPERCASE-докстринг 3-5 слов (рус.); в конце каждого класса пример использования; type hints везде; PEP 8 + `ruff`. Других комментариев нет.
- Координаты — в пространстве тайла `(row, col)`; позиции во фронт-кадре округляются до сотых.
- Лимит роя — суммарно ≤ 30 бортов (422 при превышении).
- Обратная совместимость: `POST /simulation/flights` и `WS /simulation/ws/{drone_id}` остаются рабочими; существующие тесты `tests/test_sim_manager.py` должны проходить без изменений их логики.
- Все команды pytest запускать из `services/app/`.

---

### Task 1: Геометрия формаций (`formation.py`)

**Files:**
- Create: `services/app/app/modules/simulation/formation.py`
- Test: `services/app/tests/test_formation.py`

**Interfaces:**
- Consumes: ничего (чистый модуль).
- Produces: `Formation(kind: str, spacing_m: float, res_m: float)`; метод `offsets(count: int, heading_deg: float) -> list[tuple[float, float]]` — список из `count` смещений `(drow, dcol)` в ячейках относительно якоря звена.

- [ ] **Step 1: Написать падающий тест**

```python
# services/app/tests/test_formation.py
import math

from app.modules.simulation.formation import Formation


class TestFormation:
    def test_line_centered_east_for_north_heading(self):
        f = Formation("line", spacing_m=20.0, res_m=10.0)
        offs = f.offsets(3, heading_deg=0.0)
        assert offs == [(0.0, -2.0), (0.0, 0.0), (0.0, 2.0)]

    def test_single_drone_is_anchor(self):
        f = Formation("wedge", spacing_m=50.0, res_m=10.0)
        assert f.offsets(1, heading_deg=123.0) == [(0.0, 0.0)]

    def test_wedge_apex_then_pairs_behind(self):
        f = Formation("wedge", spacing_m=10.0, res_m=10.0)
        offs = f.offsets(3, heading_deg=0.0)
        assert offs[0] == (0.0, 0.0)
        assert offs[1][0] == 1.0 and offs[2][0] == 1.0
        assert {round(offs[1][1], 3), round(offs[2][1], 3)} == {-1.0, 1.0}

    def test_grid_near_square(self):
        f = Formation("grid", spacing_m=10.0, res_m=10.0)
        offs = f.offsets(4, heading_deg=0.0)
        assert len(offs) == 4
        assert offs[0] == (0.0, -0.5)

    def test_spacing_scales_by_resolution(self):
        f = Formation("line", spacing_m=100.0, res_m=25.0)
        offs = f.offsets(2, heading_deg=0.0)
        assert offs == [(0.0, -2.0), (0.0, 2.0)]

    def test_unknown_kind_raises(self):
        f = Formation("blob", spacing_m=10.0, res_m=10.0)
        try:
            f.offsets(2, heading_deg=0.0)
            assert False
        except ValueError:
            assert True
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && python -m pytest tests/test_formation.py -v`
Expected: FAIL — `ModuleNotFoundError: ... simulation.formation`.

- [ ] **Step 3: Реализовать минимум**

```python
# services/app/app/modules/simulation/formation.py
from __future__ import annotations

import math


class Formation:
    """РАССТАНОВКА БОРТОВ В СТРОЮ"""

    def __init__(self, kind: str, spacing_m: float, res_m: float) -> None:
        self.kind = kind
        self.spacing = spacing_m / res_m

    # Смещения слотов
    def offsets(self, count: int, heading_deg: float) -> list[tuple[float, float]]:
        rad = math.radians(heading_deg)
        forward = (-math.cos(rad), math.sin(rad))
        right = (math.sin(rad), math.cos(rad))
        result: list[tuple[float, float]] = []
        for back, lat in self._slots(count):
            drow = -back * forward[0] + lat * right[0]
            dcol = -back * forward[1] + lat * right[1]
            result.append((round(drow, 10) + 0.0, round(dcol, 10) + 0.0))
        return result

    # Сетка слотов
    def _slots(self, count: int) -> list[tuple[float, float]]:
        if self.kind == "line":
            mid = (count - 1) / 2.0
            return [(0.0, (i - mid) * self.spacing) for i in range(count)]
        if self.kind == "wedge":
            slots = [(0.0, 0.0)]
            for i in range(1, count):
                rank = (i + 1) // 2
                side = -1.0 if i % 2 else 1.0
                slots.append((rank * self.spacing, side * rank * self.spacing))
            return slots
        if self.kind == "grid":
            ncols = math.ceil(math.sqrt(count))
            mid = (ncols - 1) / 2.0
            slots = []
            for i in range(count):
                r, c = divmod(i, ncols)
                slots.append((r * self.spacing, (c - mid) * self.spacing))
            return slots
        raise ValueError(f"неизвестный строй: {self.kind}")


# Пример использования
# f = Formation("wedge", spacing_m=80.0, res_m=10.0)
# slots = f.offsets(8, heading_deg=45.0)
```

Примечание: `round(..., 10) + 0.0` гасит знаковый ноль (`-0.0`), чтобы сравнения в тестах были чистыми.

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && python -m pytest tests/test_formation.py -v`
Expected: PASS (6 passed).

- [ ] **Step 5: Коммит**

```bash
git add services/app/app/modules/simulation/formation.py services/app/tests/test_formation.py
git commit -m "feat(sim): геометрия формаций роя (line/wedge/grid)"
```

---

### Task 2: Схемы роя + метрики (`schemas.py`, `core/metrics.py`)

**Files:**
- Modify: `services/app/app/modules/simulation/schemas.py`
- Modify: `services/app/app/core/metrics.py`
- Test: `services/app/tests/test_swarm_schemas.py`

**Interfaces:**
- Consumes: `WaypointIn`, `GnssLoss` (существующие в `schemas.py`).
- Produces: `FormationSpec`, `GroupSpec`, `SwarmStartIn` (Pydantic); метрики `swarm_drones_active`, `trn_solves_inflight` (Gauge).

- [ ] **Step 1: Написать падающий тест**

```python
# services/app/tests/test_swarm_schemas.py
import pytest
from pydantic import ValidationError

from app.modules.simulation.schemas import GnssLoss, SwarmStartIn, WaypointIn


def _group(prefix, count):
    return {
        "group_id": prefix, "tile": "demo_256_r0c0_std420_mountain",
        "formation": {"kind": "wedge", "count": count, "spacing_m": 80.0},
        "leader_waypoints": [{"row": 10, "col": 10}, {"row": 40, "col": 40}],
        "gnss_loss": {"from_s": 5, "to_s": 20}, "drone_id_prefix": prefix,
    }


class TestSwarmSchemas:
    def test_valid_swarm(self):
        sw = SwarmStartIn(groups=[_group("alpha", 8), _group("bravo", 6)])
        assert sw.groups[0].formation.count == 8
        assert sw.groups[1].drone_id_prefix == "bravo"

    def test_total_count_capped_at_30(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[_group("alpha", 20), _group("bravo", 20)])

    def test_requires_at_least_one_waypoint(self):
        bad = _group("alpha", 4)
        bad["leader_waypoints"] = []
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[bad])

    def test_empty_groups_rejected(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[])
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && python -m pytest tests/test_swarm_schemas.py -v`
Expected: FAIL — `ImportError: cannot import name 'SwarmStartIn'`.

- [ ] **Step 3: Добавить схемы**

В конец `services/app/app/modules/simulation/schemas.py` дописать (импорт-строку наверху заменить):

```python
from typing import Literal

from pydantic import BaseModel, Field, model_validator
```

```python
class FormationSpec(BaseModel):
    """СТРОЙ ЗВЕНА РОЯ"""

    kind: Literal["line", "wedge", "grid"] = "line"
    count: int = Field(..., ge=1, le=30, description="Бортов в звене")
    spacing_m: float = Field(default=80.0, gt=0, description="Интервал строя, м")


# Пример использования
# spec = FormationSpec(kind="wedge", count=8, spacing_m=80.0)


class GroupSpec(BaseModel):
    """ЗВЕНО РОЯ НА ТАЙЛЕ"""

    group_id: str
    tile: str
    formation: FormationSpec
    leader_waypoints: list[WaypointIn] = Field(..., min_length=1)
    speed: float = Field(default=30.0, gt=0, description="Путевая скорость, м/с")
    baro_alt: float | None = Field(default=None, description="Барометрическая высота, м")
    gnss_loss: GnssLoss
    noise_m: float = Field(default=2.0, ge=0, description="Шум радиовысотомера, м")
    drone_id_prefix: str


# Пример использования
# g = GroupSpec(group_id="grp-1", tile="kavkaz_256_r0c0_std420_mountain",
#               formation=FormationSpec(count=8), leader_waypoints=[WaypointIn(row=10, col=10)],
#               gnss_loss=GnssLoss(from_s=5, to_s=20), drone_id_prefix="alpha")


class SwarmStartIn(BaseModel):
    """ВХОД: СТАРТ РОЯ"""

    groups: list[GroupSpec] = Field(..., min_length=1)

    # Лимит роя
    @model_validator(mode="after")
    def _cap_total(self) -> "SwarmStartIn":
        total = sum(g.formation.count for g in self.groups)
        if total > 30:
            raise ValueError("рой не более 30 бортов")
        return self


# Пример использования
# sw = SwarmStartIn(groups=[GroupSpec(...), GroupSpec(...)])
```

- [ ] **Step 4: Добавить метрики**

В конец `services/app/app/core/metrics.py`:

```python
swarm_drones_active = Gauge(
    "swarm_drones_active",
    "Активных бортов в рое",
)
trn_solves_inflight = Gauge(
    "trn_solves_inflight",
    "Параллельных TRN-solve в полёте",
)
```

- [ ] **Step 5: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && python -m pytest tests/test_swarm_schemas.py -v`
Expected: PASS (4 passed).

- [ ] **Step 6: Коммит**

```bash
git add services/app/app/modules/simulation/schemas.py services/app/app/core/metrics.py services/app/tests/test_swarm_schemas.py
git commit -m "feat(sim): схемы роя (звенья/формации) + метрики swarm"
```

---

### Task 3: Дооснастить `_run` реестром, семафором, focus-гейтингом

Поведение легаси не меняется (тесты `test_sim_manager.py` зелёные), но `_run` теперь пишет последний кадр в `_states`, оборачивает `solve` семафором и считает heatmap только для «своего» борта.

**Files:**
- Modify: `services/app/app/modules/simulation/manager.py`
- Test: `services/app/tests/test_sim_manager.py` (существующий — регрессия), `services/app/tests/test_swarm_manager.py` (новый — реестр/семафор/focus)

**Interfaces:**
- Consumes: `swarm_drones_active`, `trn_solves_inflight` (Task 2).
- Produces: на `SimManager` появляются поля `_states: dict[str, dict]`, `_heat: dict[str, dict]`, `_swarm_ids: set[str]`, `_groups: dict[str, str]`, `_focus: str | None`, `_solve_sem: asyncio.Semaphore`, `_scenes: dict[str, TileScene]`; методы `_scene(tile) -> TileScene`, `_baro(scene, baro_alt) -> float`, `_focus_match(drone_id) -> bool`, `set_focus(drone_id: str | None) -> None`; параметры `__init__`: `snapshot_hz: float = 4.0`, `max_parallel_solves: int = 8`.

- [ ] **Step 1: Написать падающие тесты реестра/семафора/focus**

```python
# services/app/tests/test_swarm_manager.py
import asyncio

import numpy as np
import rasterio

from app.modules.simulation.manager import SimManager
from app.modules.simulation.schemas import FlightStartIn, GnssLoss, WaypointIn


def _tiles_dir(tmp_path):
    d = tmp_path / "256"
    d.mkdir(parents=True)
    rows, cols = 64, 64
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    heights = (80 * np.sin(cc * 0.2) + 40 * np.cos(rr * 0.13)).astype("float32")
    transform = rasterio.transform.from_origin(0.0, 640.0, 10.0, 10.0)
    with rasterio.open(
        d / "demo_256_r0c0_std420_mountain.tif", "w", driver="GTiff",
        height=rows, width=cols, count=1, dtype="float32",
        crs="EPSG:32638", transform=transform, nodata=None,
    ) as dst:
        dst.write(heights, 1)
    return tmp_path


def _flight(drone_id, **kw):
    base = dict(
        drone_id=drone_id, tile="demo_256_r0c0_std420_mountain",
        waypoints=[WaypointIn(row=32, col=60)], speed=20.0,
        gnss_loss=GnssLoss(from_s=0.1, to_s=10.0),
    )
    base.update(kw)
    return FlightStartIn(**base)


class TestRunRegistry:
    async def test_run_populates_state_registry(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, min_window=4)
        await m.start_flight(_flight("uav-1"))
        await asyncio.sleep(0.3)
        state = m._states["uav-1"]
        await m.stop("uav-1")
        assert state["type"] == "telemetry"
        assert "truth" in state and "est" in state

    async def test_stop_clears_registry(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, min_window=4)
        await m.start_flight(_flight("uav-1"))
        await asyncio.sleep(0.2)
        await m.stop("uav-1")
        assert "uav-1" not in m._states

    async def test_scene_cache_loads_once(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path))
        a = m._scene("demo_256_r0c0_std420_mountain")
        b = m._scene("demo_256_r0c0_std420_mountain")
        assert a is b

    async def test_legacy_drone_emits_heatmap_without_focus(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.1, min_window=4)
        await m.start_flight(_flight("uav-1", gnss_loss=GnssLoss(from_s=0.0, to_s=10.0)))
        await asyncio.sleep(0.4)
        emitted = "uav-1" in m._heat
        await m.stop("uav-1")
        assert emitted
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd services/app && python -m pytest tests/test_swarm_manager.py -v`
Expected: FAIL — `AttributeError: 'SimManager' object has no attribute '_states'`.

- [ ] **Step 3: Расширить `__init__`**

Заменить тело `__init__` (строки от `self.tiles_dir = ...` до `self._queues: ... = {}`) на:

```python
    def __init__(
        self,
        tiles_dir: str | Path,
        tick_hz: float = 5.0,
        heatmap_every: float = 1.0,
        window: int = 64,
        n_offsets: int = 64,
        min_window: int = 16,
        snapshot_hz: float = 4.0,
        max_parallel_solves: int = 8,
    ) -> None:
        self.tiles_dir = Path(tiles_dir)
        self.tick_hz = tick_hz
        self.heatmap_every = heatmap_every
        self.window = window
        self.n_offsets = n_offsets
        self.min_window = min_window
        self.snapshot_hz = snapshot_hz
        self._runners: dict[str, asyncio.Task] = {}
        self._drones: dict[str, MockDrone] = {}
        self._queues: dict[str, asyncio.Queue] = {}
        self._scenes: dict[str, TileScene] = {}
        self._states: dict[str, dict] = {}
        self._heat: dict[str, dict] = {}
        self._swarm_ids: set[str] = set()
        self._groups: dict[str, str] = {}
        self._focus: str | None = None
        self._solve_sem = asyncio.Semaphore(max_parallel_solves)
```

- [ ] **Step 4: Добавить хелперы `_scene`, `_baro`, `_focus_match`, `set_focus`**

Сразу после метода `_tile_path` (после строки `raise FileNotFoundError(...)`) вставить:

```python
    # Сцена из кэша
    def _scene(self, tile: str) -> TileScene:
        scene = self._scenes.get(tile)
        if scene is None:
            scene = TileScene.load(self._tile_path(tile), name=tile)
            self._scenes[tile] = scene
        return scene

    # Базовая высота
    def _baro(self, scene: TileScene, baro_alt: float | None) -> float:
        if baro_alt is not None:
            return baro_alt
        return float(scene.heights.max()) + 500.0

    # Нужен ли heatmap
    def _focus_match(self, drone_id: str) -> bool:
        if drone_id in self._swarm_ids:
            return self._focus == drone_id
        return True

    # Сменить фокус
    def set_focus(self, drone_id: str | None) -> None:
        self._focus = drone_id
```

- [ ] **Step 5: Переиспользовать `_scene`/`_baro` в `start_flight`**

В `start_flight` заменить строки:

```python
        scene = TileScene.load(self._tile_path(params.tile), name=params.tile)
        baro = params.baro_alt if params.baro_alt is not None else float(scene.heights.max()) + 500.0
```

на:

```python
        scene = self._scene(params.tile)
        baro = self._baro(scene, params.baro_alt)
```

- [ ] **Step 6: Дооснастить `_run` (реестр, семафор, focus, метрики)**

В `manager.py` добавить импорт метрик под существующими импортами:

```python
from app.core.metrics import swarm_drones_active, trn_solves_inflight
```

В методе `_run` внести три точечные правки.

(а) Блок `solve` — заменить:

```python
                if len(profile) >= self.min_window:
                    measured = np.asarray(profile, dtype=float)
                    fix = await asyncio.to_thread(solver.solve, measured, trn_anchor)
                    last_az = fix.azimuth
```

на:

```python
                if len(profile) >= self.min_window:
                    measured = np.asarray(profile, dtype=float)
                    async with self._solve_sem:
                        trn_solves_inflight.inc()
                        try:
                            fix = await asyncio.to_thread(solver.solve, measured, trn_anchor)
                        finally:
                            trn_solves_inflight.dec()
                    last_az = fix.azimuth
```

(б) Публикация телеметрии — заменить:

```python
            queue.put_nowait({
                "type": "telemetry", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                "truth": truth, "est": est, "source": source, "error_m": error_m,
            })
```

на:

```python
            tele_payload = {
                "type": "telemetry", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                "truth": truth, "est": est, "source": source, "error_m": error_m,
            }
            queue.put_nowait(tele_payload)
            self._states[drone.aircraft_id] = tele_payload
```

(в) Heatmap — заменить условие и публикацию:

```python
            if fix is not None and elapsed - last_heat >= self.heatmap_every:
                last_heat = elapsed
                best_az, best_off = divmod(int(fix.corr.argmax()), fix.corr.shape[1])
                queue.put_nowait({
                    "type": "heatmap", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                    "azimuths": list(range(360)),
                    "offsets": list(range(fix.corr.shape[1])),
                    "corr": fix.corr.round(4).tolist(),
                    "best": {"azimuth": best_az, "offset": best_off,
                             "corr": float(fix.corr[best_az, best_off])},
                })
```

на:

```python
            if (fix is not None and self._focus_match(drone.aircraft_id)
                    and elapsed - last_heat >= self.heatmap_every):
                last_heat = elapsed
                best_az, best_off = divmod(int(fix.corr.argmax()), fix.corr.shape[1])
                heat_payload = {
                    "type": "heatmap", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                    "azimuths": list(range(360)),
                    "offsets": list(range(fix.corr.shape[1])),
                    "corr": fix.corr.round(4).tolist(),
                    "best": {"azimuth": best_az, "offset": best_off,
                             "corr": float(fix.corr[best_az, best_off])},
                }
                queue.put_nowait(heat_payload)
                self._heat[drone.aircraft_id] = heat_payload
```

- [ ] **Step 7: Чистить реестр в `stop`**

Заменить тело `stop`:

```python
    async def stop(self, drone_id: str) -> None:
        task = self._runners.pop(drone_id, None)
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._drones.pop(drone_id, None)
```

на:

```python
    async def stop(self, drone_id: str) -> None:
        task = self._runners.pop(drone_id, None)
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._drones.pop(drone_id, None)
        self._states.pop(drone_id, None)
        self._heat.pop(drone_id, None)
        self._groups.pop(drone_id, None)
        self._swarm_ids.discard(drone_id)
        swarm_drones_active.set(len(self._swarm_ids))
```

- [ ] **Step 8: Запустить новые и регрессионные тесты**

Run: `cd services/app && python -m pytest tests/test_swarm_manager.py tests/test_sim_manager.py -v`
Expected: PASS — новые 4 проходят, существующие 8 проходят без правок.

- [ ] **Step 9: Коммит**

```bash
git add services/app/app/modules/simulation/manager.py services/app/tests/test_swarm_manager.py
git commit -m "feat(sim): реестр состояний + семафор solve + focus-гейтинг в _run"
```

---

### Task 4: Старт роя + broadcaster (коалесинг кадров)

**Files:**
- Modify: `services/app/app/modules/simulation/manager.py`
- Test: `services/app/tests/test_swarm_manager.py`

**Interfaces:**
- Consumes: `Formation` (Task 1), `SwarmStartIn`/`GroupSpec` (Task 2), реестр/хелперы (Task 3).
- Produces: класс `SwarmBroadcaster` (`register`/`unregister`/`broadcast`); на `SimManager` — `start_swarm(params: SwarmStartIn) -> dict`, `_snapshot() -> dict`, `_broadcast_loop()`, `_ensure_broadcaster()`, `register_swarm(ws)`, `unregister_swarm(ws)`; поля `_swarm_conns: SwarmBroadcaster`, `_broadcaster_task: asyncio.Task | None`.

- [ ] **Step 1: Написать падающие тесты роя/коалесинга**

Дописать в `services/app/tests/test_swarm_manager.py`:

```python
from app.modules.simulation.schemas import FormationSpec, GroupSpec, SwarmStartIn


def _swarm(prefix="alpha", kind="line", count=4):
    return SwarmStartIn(groups=[GroupSpec(
        group_id=prefix, tile="demo_256_r0c0_std420_mountain",
        formation=FormationSpec(kind=kind, count=count, spacing_m=40.0),
        leader_waypoints=[WaypointIn(row=20, col=20), WaypointIn(row=40, col=44)],
        speed=20.0, gnss_loss=GnssLoss(from_s=100.0, to_s=200.0),
        drone_id_prefix=prefix,
    )])


class TestSwarm:
    async def test_start_swarm_spawns_all_drones(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        res = await m.start_swarm(_swarm(count=5))
        await asyncio.sleep(0.15)
        assert len(res["started"]) == 5
        assert set(res["started"]) == {f"alpha-{i}" for i in range(5)}
        assert all(f"alpha-{i}" in m._states for i in range(5))
        await m.stop_all()

    async def test_swarm_drones_share_one_scene(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        await m.start_swarm(_swarm(count=3))
        scenes = {id(m._drones[f"alpha-{i}"].scene) for i in range(3)}
        await m.stop_all()
        assert len(scenes) == 1

    async def test_snapshot_coalesces_all_drones_in_one_frame(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        await m.start_swarm(_swarm(count=4))
        await asyncio.sleep(0.15)
        frame = m._snapshot()
        await m.stop_all()
        assert frame["type"] == "swarm"
        assert len(frame["drones"]) == 4
        ids = {d["id"] for d in frame["drones"]}
        assert ids == {f"alpha-{i}" for i in range(4)}
        assert all(d["g"] == "alpha" for d in frame["drones"])

    async def test_broadcaster_pushes_to_connection(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, snapshot_hz=20.0)

        class FakeWS:
            def __init__(self):
                self.frames = []

            async def send_json(self, payload):
                self.frames.append(payload)

        ws = FakeWS()
        m.register_swarm(ws)
        await m.start_swarm(_swarm(count=3))
        await asyncio.sleep(0.3)
        await m.stop_all()
        assert ws.frames
        assert ws.frames[-1]["type"] == "swarm"
        assert len(ws.frames[-1]["drones"]) == 3

    async def test_missing_tile_reports_error_not_crash(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        sw = _swarm(count=2)
        sw.groups[0].tile = "nope_256_r0c0_std420_mountain"
        res = await m.start_swarm(sw)
        await m.stop_all()
        assert res["started"] == []
        assert res["errors"] and res["errors"][0]["group_id"] == "alpha"
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd services/app && python -m pytest tests/test_swarm_manager.py::TestSwarm -v`
Expected: FAIL — `AttributeError: 'SimManager' object has no attribute 'start_swarm'`.

- [ ] **Step 3: Добавить `SwarmBroadcaster`**

В `manager.py` добавить импорты сверху:

```python
from app.modules.simulation.formation import Formation
from app.modules.simulation.schemas import CommandIn, FlightStartIn, SwarmStartIn
```

(существующую строку импорта schemas заменить на эту — добавлен `SwarmStartIn`).

Перед классом `SimManager` добавить:

```python
class SwarmBroadcaster:
    """РЕЕСТР SWARM-WS ПОДКЛЮЧЕНИЙ"""

    def __init__(self) -> None:
        self._conns: set = set()

    # Регистрация сокета
    def register(self, ws: object) -> None:
        self._conns.add(ws)

    # Снятие сокета
    def unregister(self, ws: object) -> None:
        self._conns.discard(ws)

    # Рассылка кадра
    async def broadcast(self, payload: object) -> None:
        for ws in list(self._conns):
            try:
                await ws.send_json(payload)
            except Exception:
                self.unregister(ws)


# Пример использования
# b = SwarmBroadcaster(); b.register(ws); await b.broadcast({"type": "swarm"})
```

- [ ] **Step 4: Завести поля broadcaster в `__init__`**

В `__init__` (после `self._focus: str | None = None`) добавить:

```python
        self._swarm_conns = SwarmBroadcaster()
        self._broadcaster_task: asyncio.Task | None = None
```

- [ ] **Step 5: Реализовать `start_swarm` и broadcaster**

Добавить методы в `SimManager` (после `start_flight`):

```python
    # Старт роя
    async def start_swarm(self, params: SwarmStartIn) -> dict:
        await self.stop_all()
        self._ensure_broadcaster()
        started: list[str] = []
        errors: list[dict] = []
        for grp in params.groups:
            try:
                scene = self._scene(grp.tile)
            except FileNotFoundError as exc:
                errors.append({"group_id": grp.group_id, "error": str(exc)})
                continue
            anchor = scene.center
            first = (grp.leader_waypoints[0].row, grp.leader_waypoints[0].col)
            heading = math.degrees(math.atan2(first[1] - anchor[1], -(first[0] - anchor[0]))) % 360.0
            formation = Formation(grp.formation.kind, grp.formation.spacing_m, scene.res_m)
            baro = self._baro(scene, grp.baro_alt)
            step_cells = grp.speed * (1.0 / self.tick_hz) / scene.res_m
            for i, (drow, dcol) in enumerate(formation.offsets(grp.formation.count, heading)):
                drone_id = f"{grp.drone_id_prefix}-{i}"
                self._swarm_ids.add(drone_id)
                self._groups[drone_id] = grp.group_id
                drone = MockDrone(drone_id, scene, (anchor[0] + drow, anchor[1] + dcol),
                                  grp.speed, baro, noise_m=grp.noise_m, seed=i)
                drone.set_waypoints([(w.row + drow, w.col + dcol) for w in grp.leader_waypoints])
                solver = TrnSolver(scene.heights, n_offsets=self.n_offsets, step=step_cells)
                flight = FlightStartIn(
                    drone_id=drone_id, tile=grp.tile, waypoints=grp.leader_waypoints,
                    speed=grp.speed, baro_alt=grp.baro_alt, gnss_loss=grp.gnss_loss,
                    noise_m=grp.noise_m,
                )
                self._drones[drone_id] = drone
                self.queue_for(drone_id)
                self._runners[drone_id] = asyncio.create_task(self._run(drone, scene, solver, flight))
                started.append(drone_id)
        swarm_drones_active.set(len(self._swarm_ids))
        return {"started": started, "errors": errors, "groups": dict(self._groups)}

    # Кадр роя
    def _snapshot(self) -> dict:
        drones: list[dict] = []
        ts = 0.0
        for drone_id, tele in list(self._states.items()):
            ts = max(ts, tele["ts"])
            truth, est = tele["truth"], tele["est"]
            drones.append({
                "id": drone_id, "g": self._groups.get(drone_id, ""),
                "truth": [round(truth["row"], 2), round(truth["col"], 2)],
                "est": [round(est["row"], 2), round(est["col"], 2)],
                "src": tele["source"], "conf": round(est["confidence"], 3),
                "err": round(tele["error_m"], 2),
            })
        frame: dict = {"type": "swarm", "ts": round(ts, 2), "drones": drones}
        if self._focus is not None and self._focus in self._heat:
            frame["focus"] = {"id": self._focus, "heatmap": self._heat[self._focus]}
        return frame

    # Цикл рассылки
    async def _broadcast_loop(self) -> None:
        interval = 1.0 / self.snapshot_hz
        while True:
            await asyncio.sleep(interval)
            if self._states:
                await self._swarm_conns.broadcast(self._snapshot())

    # Запуск рассылки
    def _ensure_broadcaster(self) -> None:
        if self._broadcaster_task is None or self._broadcaster_task.done():
            self._broadcaster_task = asyncio.create_task(self._broadcast_loop())

    # Подключить swarm-WS
    def register_swarm(self, ws: object) -> None:
        self._swarm_conns.register(ws)
        self._ensure_broadcaster()

    # Отключить swarm-WS
    def unregister_swarm(self, ws: object) -> None:
        self._swarm_conns.unregister(ws)
```

- [ ] **Step 6: Останавливать broadcaster в `stop_all`**

Заменить:

```python
    async def stop_all(self) -> None:
        for drone_id in list(self._runners):
            await self.stop(drone_id)
```

на:

```python
    async def stop_all(self) -> None:
        for drone_id in list(self._runners):
            await self.stop(drone_id)
        if self._broadcaster_task is not None:
            self._broadcaster_task.cancel()
            try:
                await self._broadcaster_task
            except asyncio.CancelledError:
                pass
            self._broadcaster_task = None
```

- [ ] **Step 7: Запустить тесты роя + регрессию**

Run: `cd services/app && python -m pytest tests/test_swarm_manager.py tests/test_sim_manager.py -v`
Expected: PASS (все).

- [ ] **Step 8: Коммит**

```bash
git add services/app/app/modules/simulation/manager.py services/app/tests/test_swarm_manager.py
git commit -m "feat(sim): старт роя звеньями + broadcaster коалесинга кадров"
```

---

### Task 5: REST/WS-эндпоинты роя (`router.py`)

**Files:**
- Modify: `services/app/app/modules/simulation/router.py`
- Test: `services/app/tests/test_swarm_router.py`

**Interfaces:**
- Consumes: `SimManager.start_swarm`, `register_swarm`, `unregister_swarm`, `set_focus` (Task 3-4); `SwarmStartIn` (Task 2).
- Produces: `POST /simulation/swarm`; `WS /simulation/swarm/ws` (входящее `{"focus": "<id>"|null}`).

- [ ] **Step 1: Написать падающий тест**

```python
# services/app/tests/test_swarm_router.py
import numpy as np
import rasterio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.simulation import router as sim_router


def _make_tile(tmp_path):
    d = tmp_path / "256"
    d.mkdir(parents=True)
    rows, cols = 64, 64
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    heights = (80 * np.sin(cc * 0.2) + 40 * np.cos(rr * 0.13)).astype("float32")
    transform = rasterio.transform.from_origin(0.0, 640.0, 10.0, 10.0)
    with rasterio.open(
        d / "demo_256_r0c0_std420_mountain.tif", "w", driver="GTiff",
        height=rows, width=cols, count=1, dtype="float32",
        crs="EPSG:32638", transform=transform, nodata=None,
    ) as dst:
        dst.write(heights, 1)
    return tmp_path


def _client(tmp_path):
    from app.modules.simulation.manager import SimManager
    sim_router.sim_manager = SimManager(_make_tile(tmp_path), tick_hz=20.0, snapshot_hz=20.0)
    app = FastAPI()
    app.include_router(sim_router.router)
    return TestClient(app)


def _body():
    return {"groups": [{
        "group_id": "alpha", "tile": "demo_256_r0c0_std420_mountain",
        "formation": {"kind": "line", "count": 3, "spacing_m": 40.0},
        "leader_waypoints": [{"row": 20, "col": 20}, {"row": 40, "col": 44}],
        "speed": 20.0, "gnss_loss": {"from_s": 100.0, "to_s": 200.0},
        "drone_id_prefix": "alpha",
    }]}


class TestSwarmRouter:
    def test_start_swarm_returns_started_ids(self, tmp_path):
        client = _client(tmp_path)
        resp = client.post("/simulation/swarm", json=_body())
        assert resp.status_code == 200
        assert set(resp.json()["started"]) == {"alpha-0", "alpha-1", "alpha-2"}

    def test_over_limit_rejected(self, tmp_path):
        client = _client(tmp_path)
        body = _body()
        body["groups"][0]["formation"]["count"] = 31
        resp = client.post("/simulation/swarm", json=body)
        assert resp.status_code == 422

    def test_swarm_ws_streams_frame(self, tmp_path):
        client = _client(tmp_path)
        client.post("/simulation/swarm", json=_body())
        with client.websocket_connect("/simulation/swarm/ws") as ws:
            frame = ws.receive_json()
            assert frame["type"] == "swarm"
            assert len(frame["drones"]) == 3
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd services/app && python -m pytest tests/test_swarm_router.py -v`
Expected: FAIL — 404 на `/simulation/swarm`.

- [ ] **Step 3: Добавить эндпоинты**

В `router.py` заменить строку импорта схем:

```python
from app.modules.simulation.schemas import CommandIn, FlightStartIn, TileOut
```

на:

```python
from app.modules.simulation.schemas import CommandIn, FlightStartIn, SwarmStartIn, TileOut
```

Перед `# Пример использования` в конце файла добавить:

```python
# Старт роя
@router.post("/swarm", summary="Запустить рой звеньями")
async def start_swarm(params: SwarmStartIn) -> dict:
    return await sim_manager.start_swarm(params)


# Поток роя
@router.websocket("/swarm/ws")
async def swarm_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    sim_manager.register_swarm(websocket)
    try:
        while True:
            msg = await websocket.receive_json()
            if "focus" in msg:
                sim_manager.set_focus(msg["focus"])
    except WebSocketDisconnect:
        pass
    finally:
        sim_manager.unregister_swarm(websocket)
```

- [ ] **Step 4: Запустить тест роутера + полную регрессию модуля**

Run: `cd services/app && python -m pytest tests/test_swarm_router.py tests/test_swarm_manager.py tests/test_sim_manager.py tests/test_formation.py tests/test_swarm_schemas.py -v`
Expected: PASS (все).

- [ ] **Step 5: Линт**

Run: `cd services/app && ruff check app/modules/simulation app/core/metrics.py`
Expected: `All checks passed!` (при ошибках — починить и перезапустить).

- [ ] **Step 6: Коммит**

```bash
git add services/app/app/modules/simulation/router.py services/app/tests/test_swarm_router.py
git commit -m "feat(sim): REST+WS эндпоинты роя (POST /swarm, WS /swarm/ws)"
```

---

### Task 6: Обновить модульный бриф (`CLAUDE.md`)

**Files:**
- Modify: `services/app/app/modules/simulation/CLAUDE.md`

**Interfaces:** документация; кода не трогает.

- [ ] **Step 1: Дополнить бриф разделом про рой**

В `services/app/app/modules/simulation/CLAUDE.md` в раздел **Эндпоинты** добавить:

```markdown
- `POST /simulation/swarm` — старт роя звеньями: `SwarmStartIn` (groups[] —
  каждое звено: tile, formation{kind,count,spacing_m}, leader_waypoints, gnss_loss,
  drone_id_prefix). Лимит роя — 30 бортов. Возвращает `{started, errors, groups}`.
- `WS /simulation/swarm/ws` — агрегированный стрим роя: один кадр `swarm`
  (коалесинг всех бортов на `snapshot_hz`); входящее `{focus: id}` включает heatmap
  только для выбранного борта.
```

Раздел **Компоненты** дополнить:

```markdown
`formation.py` (`Formation` — слоты строя line/wedge/grid), `SwarmBroadcaster`
(реестр swarm-WS) и реестр `_states` last-write-wins в `manager.py`. Тяжёлый `solve`
ограничен `asyncio.Semaphore(max_parallel_solves)`; метрики `swarm_drones_active`,
`trn_solves_inflight`.
```

Раздел **Статус** заменить на:

```markdown
**Статус.** Демо: одиночный полёт и рой (10-30 бортов звеньями) на прямой корреляции
(не частичный фильтр). См. спеки `docs/superpowers/specs/2026-06-27-trn-simulation-design.md`
и `docs/superpowers/specs/2026-06-27-swarm-simulation-design.md`.
```

- [ ] **Step 2: Коммит**

```bash
git add services/app/app/modules/simulation/CLAUDE.md
git commit -m "docs(sim): бриф модуля — рой звеньями, агрегированный WS"
```

---

## Самопроверка плана

**Покрытие спеки:**
- Модель звеньев (тайл+формация, разные звенья — разные тайлы) → Task 2 (схемы) + Task 4 (`start_swarm`).
- Формации line/wedge/grid → Task 1.
- WS-оптимизация: коалесинг + broadcaster → Task 4; last-write-wins реестр → Task 3; heatmap только focus → Task 3 (`_focus_match`) + Task 4 (`_snapshot`) + Task 5 (focus по WS).
- Управление нагрузкой: семафор solve → Task 3; кэш сцен → Task 3 (`_scene`); метрики → Task 2 + Task 3.
- Крайние случаи: битый тайл → Task 4 (`errors`); лимит роя → Task 2; обратная совместимость → Task 3 (регрессия `test_sim_manager.py`).
- Тесты по всем пунктам → Tasks 1-5.

**Отступление от спеки (осознанное):** lat/lon в кадр роя НЕ кладём — текущая одиночная телеметрия их тоже не содержит, фронт ставит борт по `(row, col)` через сетку `GET /navigation/dem` (как в одиночном демо). Добавление lat/lon потребовало бы новой плумбинг-логики `transform→EPSG:4326` без потребителя — YAGNI. Кадр несёт `g` (group_id) и `(row,col)`; маппинг звено→тайл есть в ответе `start_swarm`.

**Плейсхолдеры:** нет — каждый шаг содержит конкретный код/команду.

**Согласованность типов:** `_states[id]` хранит payload телеметрии с ключами `truth/est/source/error_m/ts` (Task 3), `_snapshot` читает ровно эти ключи (Task 4). `set_focus`/`_focus_match`/`_focus` согласованы между Task 3 и 4. `register_swarm`/`unregister_swarm`/`SwarmBroadcaster.broadcast` согласованы между Task 4 и 5.
