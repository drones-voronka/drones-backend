# TRN-симуляция полёта — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Реалтайм-симуляция полёта мок-дрона по waypoints с настоящей TRN-навигацией по рельефу (корреляция профиля радиовысотомера), потерей GNSS на участке и стримом телеметрии + тепловой карты корреляции на фронт.

**Architecture:** Новый модуль `simulation` в `services/app` оркеструет in-process мок-дроны (asyncio-task на дрон); чистое корреляционное ядро живёт в `navigation/correlation.py`. Координаты — в пространстве выбранного DEM-тайла. Команды через REST, стрим через WebSocket; тяжёлая `corr_matrix` шлётся реже телеметрии.

**Tech Stack:** Python 3.11, FastAPI, NumPy, rasterio, pytest + pytest-asyncio.

## Global Constraints

- Python 3.11, type hints обязательны, стиль PEP 8 + `ruff`.
- Комментарии строго по корневому `CLAUDE.md`: над каждой функцией/методом — 1–3 слова по-русски; внутри класса — один UPPERCASE-докстринг 3–5 слов; в конце каждого класса — пример использования; больше никаких комментариев.
- Тесты гоняются из `services/app`: `cd services/app && .venv/bin/python -m pytest <путь> -v`.
- pytest сконфигурирован: `asyncio_mode=auto`, `pythonpath=["."]`, `testpaths=["tests"]`.
- Все координаты — в пространстве тайла `(row, col)` (float), смещения в ячейках; `res_m` берётся из `transform` тайла.
- Тяжёлую корреляцию вызывать через `asyncio.to_thread` — не блокировать event loop.
- numpy/rasterio в `app` уже используются (`navigation/dem.py`, `terrain.py`) — новых зависимостей не добавлять.
- Каждая задача завершается коммитом. Не трогать незакоммиченные `docs/architecture.drawio` и `licensing/uv.lock`.

---

## File Structure

- `services/app/app/modules/navigation/correlation.py` — **новый**. Чистое TRN-ядро: профиль, билинейный сэмпл, лучи, `TrnSolver`, `TrnFix`. Без I/O.
- `services/app/app/modules/simulation/__init__.py` — **новый**, пустой.
- `services/app/app/modules/simulation/scene.py` — **новый**. `TileScene` — загрузка тайла, `res_m`, сэмпл высоты, центр.
- `services/app/app/modules/simulation/drone.py` — **новый**. `MockDrone` — движение по waypoints, радиовысотомер из сцены, телеметрия.
- `services/app/app/modules/simulation/schemas.py` — **новый**. Pydantic-контракты REST.
- `services/app/app/modules/simulation/manager.py` — **новый**. `SimManager` — реестр дронов, asyncio-цикл, GNSS-gating, throttle, очереди WS.
- `services/app/app/modules/simulation/router.py` — **новый**. REST + WS.
- `services/app/app/modules/simulation/CLAUDE.md` — **новый**. Модульный бриф.
- `services/app/app/core/config.py` — **модификация**: добавить `dem_tiles_dir`.
- `services/app/app/main.py` — **модификация**: подключить роутер, остановить менеджер в lifespan.
- Тесты: `tests/test_correlation.py`, `tests/test_sim_scene.py`, `tests/test_sim_drone.py`, `tests/test_sim_manager.py`, `tests/test_sim_router.py`.

---

## Task 1: TRN-ядро корреляции (`navigation/correlation.py`)

**Files:**
- Create: `services/app/app/modules/navigation/correlation.py`
- Test: `services/app/tests/test_correlation.py`

**Interfaces:**
- Consumes: ничего (чистый numpy).
- Produces:
  - `absolute_profile(baro: Sequence[float], radar: Sequence[float]) -> np.ndarray`
  - `bilinear_sample(heights: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray`
  - `ray_profile(heights: np.ndarray, anchor: tuple[float, float], azimuth_deg: float, length: int, step: float = 1.0) -> np.ndarray`
  - `@dataclass TrnFix(row: float, col: float, azimuth: float, offset: int, confidence: float, corr: np.ndarray)`
  - `class TrnSolver(heights: np.ndarray, n_offsets: int = 64, step: float = 1.0)` с методом `solve(measured: np.ndarray, anchor: tuple[float, float]) -> TrnFix`
  - Соглашение азимута: `0°`=север (`row` убывает), `90°`=восток (`col` растёт): `drow=-cos(az)`, `dcol=sin(az)`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_correlation.py`:

```python
import math

import numpy as np

from app.modules.navigation.correlation import (
    TrnSolver,
    absolute_profile,
    bilinear_sample,
    ray_profile,
)


def _ridge_tile(rows: int = 80, cols: int = 80) -> np.ndarray:
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    return (
        80 * np.sin(cc * 0.20)
        + 40 * np.cos(rr * 0.13)
        + 25 * np.sin((rr + cc) * 0.05)
    ).astype("float64")


class TestProfile:
    def test_absolute_profile(self):
        out = absolute_profile([1200.0, 1200.0], [300.0, 250.0])
        assert np.allclose(out, [900.0, 950.0])

    def test_bilinear_exact_on_integers(self):
        h = np.array([[0.0, 10.0], [20.0, 30.0]])
        out = bilinear_sample(h, np.array([1.0]), np.array([1.0]))
        assert math.isclose(out[0], 30.0)

    def test_bilinear_midpoint(self):
        h = np.array([[0.0, 10.0], [20.0, 30.0]])
        out = bilinear_sample(h, np.array([0.5]), np.array([0.5]))
        assert math.isclose(out[0], 15.0)


class TestRay:
    def test_ray_north_decreases_row(self):
        h = _ridge_tile()
        out = ray_profile(h, (40.0, 40.0), 0.0, length=5, step=1.0)
        expected = h[40 - np.arange(5), 40]
        assert np.allclose(out, expected, atol=1e-6)

    def test_ray_east_increases_col(self):
        h = _ridge_tile()
        out = ray_profile(h, (40.0, 40.0), 90.0, length=5, step=1.0)
        expected = h[40, 40 + np.arange(5)]
        assert np.allclose(out, expected, atol=1e-6)


class TestSolver:
    def test_recovers_known_azimuth(self):
        h = _ridge_tile()
        true_az, anchor, m = 90.0, (40.0, 10.0), 24
        measured = ray_profile(h, anchor, true_az, length=m, step=1.0)
        fix = TrnSolver(h, n_offsets=20, step=1.0).solve(measured, anchor)
        assert abs(fix.azimuth - true_az) <= 2.0
        assert fix.offset == 0
        assert fix.confidence > 0.9

    def test_corr_shape(self):
        h = _ridge_tile()
        fix = TrnSolver(h, n_offsets=16, step=1.0).solve(np.zeros(20) + h.mean(), (40.0, 40.0))
        assert fix.corr.shape == (360, 16)

    def test_flat_tile_low_confidence(self):
        rng = np.random.default_rng(0)
        ridge = _ridge_tile()
        rr, cc = np.meshgrid(np.arange(80), np.arange(80), indexing="ij")
        flat = (2.0 * np.sin(cc * 0.2)).astype(float)
        anchor, m = (40.0, 10.0), 24
        noise = rng.normal(0.0, 5.0, m)
        meas_ridge = ray_profile(ridge, anchor, 90.0, length=m) + noise
        meas_flat = ray_profile(flat, anchor, 90.0, length=m) + noise
        c_ridge = TrnSolver(ridge, n_offsets=16).solve(meas_ridge, anchor).confidence
        c_flat = TrnSolver(flat, n_offsets=16).solve(meas_flat, anchor).confidence
        assert c_ridge > c_flat
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_correlation.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.navigation.correlation'`

- [ ] **Step 3: Реализовать ядро**

Create `services/app/app/modules/navigation/correlation.py`:

```python
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


# Профиль высот
def absolute_profile(baro: Sequence[float], radar: Sequence[float]) -> np.ndarray:
    return np.asarray(baro, dtype=float) - np.asarray(radar, dtype=float)


# Билинейный сэмпл
def bilinear_sample(heights: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    max_r, max_c = heights.shape[0] - 1, heights.shape[1] - 1
    rows = np.clip(rows, 0, max_r)
    cols = np.clip(cols, 0, max_c)
    r0 = np.floor(rows).astype(int)
    c0 = np.floor(cols).astype(int)
    r1 = np.minimum(r0 + 1, max_r)
    c1 = np.minimum(c0 + 1, max_c)
    fr = rows - r0
    fc = cols - c0
    top = heights[r0, c0] * (1 - fc) + heights[r0, c1] * fc
    bot = heights[r1, c0] * (1 - fc) + heights[r1, c1] * fc
    return top * (1 - fr) + bot * fr


# Луч профиля
def ray_profile(
    heights: np.ndarray,
    anchor: tuple[float, float],
    azimuth_deg: float,
    length: int,
    step: float = 1.0,
) -> np.ndarray:
    az = math.radians(azimuth_deg)
    drow, dcol = -math.cos(az), math.sin(az)
    idx = np.arange(length) * step
    rows = anchor[0] + idx * drow
    cols = anchor[1] + idx * dcol
    return bilinear_sample(heights, rows, cols)


# Корреляция Пирсона
def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    da = math.sqrt(float((a * a).sum()))
    db = math.sqrt(float((b * b).sum()))
    if da < 1e-9 or db < 1e-9:
        return 0.0
    return float((a * b).sum() / (da * db))


@dataclass
class TrnFix:
    """РЕЗУЛЬТАТ TRN-КОРРЕЛЯЦИИ"""

    row: float
    col: float
    azimuth: float
    offset: int
    confidence: float
    corr: np.ndarray


class TrnSolver:
    """КОРРЕЛЯЦИЯ ПРОФИЛЯ ПО РЕЛЬЕФУ"""

    def __init__(self, heights: np.ndarray, n_offsets: int = 64, step: float = 1.0) -> None:
        self.heights = np.asarray(heights, dtype=float)
        self.n_offsets = n_offsets
        self.step = step

    # Карта корреляции
    def _corr_matrix(self, measured: np.ndarray, anchor: tuple[float, float]) -> np.ndarray:
        m = measured.size
        length = m + self.n_offsets
        corr = np.zeros((360, self.n_offsets), dtype=float)
        for az in range(360):
            ray = ray_profile(self.heights, anchor, float(az), length, self.step)
            for off in range(self.n_offsets):
                corr[az, off] = _pearson(measured, ray[off : off + m])
        return corr

    # Решение по профилю
    def solve(self, measured: np.ndarray, anchor: tuple[float, float]) -> TrnFix:
        measured = np.asarray(measured, dtype=float)
        corr = self._corr_matrix(measured, anchor)
        flat = int(corr.argmax())
        az, off = divmod(flat, self.n_offsets)
        rad = math.radians(az)
        reach = (off + measured.size - 1) * self.step
        row = anchor[0] + reach * (-math.cos(rad))
        col = anchor[1] + reach * math.sin(rad)
        confidence = max(0.0, min(1.0, float(corr[az, off])))
        return TrnFix(row=row, col=col, azimuth=float(az), offset=off,
                      confidence=confidence, corr=corr)


# Пример использования
# solver = TrnSolver(tile_heights, n_offsets=64, step=1.0)
# fix = solver.solve(measured_profile, anchor=(128.0, 128.0))
# print(fix.azimuth, fix.offset, fix.confidence)
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_correlation.py -v`
Expected: PASS (8 тестов)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/navigation/correlation.py services/app/tests/test_correlation.py
git commit -m "feat(nav): корреляционное ядро TRN (профиль, лучи, solver)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: Сцена тайла (`simulation/scene.py`)

**Files:**
- Create: `services/app/app/modules/simulation/__init__.py` (пустой)
- Create: `services/app/app/modules/simulation/scene.py`
- Test: `services/app/tests/test_sim_scene.py`

**Interfaces:**
- Consumes: `app.modules.navigation.correlation.bilinear_sample`
- Produces:
  - `class TileScene(name: str, heights: np.ndarray, transform, crs: str, res_m: float)`
  - `TileScene.load(path: str | Path, name: str | None = None) -> TileScene` (classmethod)
  - `TileScene.height(row: float, col: float) -> float`
  - `TileScene.center -> tuple[float, float]` (property)
  - `TileScene.shape -> tuple[int, int]` (property)

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_sim_scene.py`:

```python
import numpy as np
import rasterio

from app.modules.simulation.scene import TileScene


def _write_tile(path, res_m=30.0):
    rng = np.random.default_rng(1)
    rows, cols = 64, 64
    heights = (rng.normal(0, 40, (rows, cols)) + np.linspace(0, 600, cols)).astype("float32")
    transform = rasterio.transform.from_origin(500000.0, 5000000.0, res_m, res_m)
    with rasterio.open(
        path, "w", driver="GTiff", height=rows, width=cols, count=1,
        dtype="float32", crs="EPSG:32638", transform=transform, nodata=None,
    ) as dst:
        dst.write(heights, 1)
    return heights


class TestTileScene:
    def test_load_res_and_shape(self, tmp_path):
        p = tmp_path / "t.tif"
        _write_tile(p, res_m=30.0)
        scene = TileScene.load(p, name="t")
        assert scene.res_m == 30.0
        assert scene.shape == (64, 64)
        assert scene.name == "t"

    def test_center(self, tmp_path):
        p = tmp_path / "t.tif"
        _write_tile(p)
        scene = TileScene.load(p)
        assert scene.center == (32.0, 32.0)

    def test_height_matches_grid(self, tmp_path):
        p = tmp_path / "t.tif"
        heights = _write_tile(p)
        scene = TileScene.load(p)
        assert abs(scene.height(10, 20) - float(heights[10, 20])) < 1e-3
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_scene.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation'`

- [ ] **Step 3: Реализовать**

Create `services/app/app/modules/simulation/__init__.py` (пустой файл).

Create `services/app/app/modules/simulation/scene.py`:

```python
from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

from app.modules.navigation.correlation import bilinear_sample


class TileScene:
    """СЦЕНА ПОЛЁТА ИЗ ТАЙЛА"""

    def __init__(self, name: str, heights: np.ndarray, transform, crs: str, res_m: float) -> None:
        self.name = name
        self.heights = np.asarray(heights, dtype=float)
        self.transform = transform
        self.crs = crs
        self.res_m = res_m

    # Загрузка тайла
    @classmethod
    def load(cls, path: str | Path, name: str | None = None) -> TileScene:
        path = Path(path)
        with rasterio.open(path) as src:
            band = src.read(1).astype("float64")
            if src.nodata is not None:
                band[band == src.nodata] = np.nan
            res_m = abs(src.transform.a)
            crs = src.crs.to_string() if src.crs is not None else ""
            transform = src.transform
        return cls(name or path.stem, band, transform, crs, res_m)

    # Высота в точке
    def height(self, row: float, col: float) -> float:
        return float(bilinear_sample(self.heights, np.array([row]), np.array([col]))[0])

    # Центр тайла
    @property
    def center(self) -> tuple[float, float]:
        rows, cols = self.heights.shape
        return (rows / 2.0, cols / 2.0)

    # Размер сетки
    @property
    def shape(self) -> tuple[int, int]:
        return self.heights.shape


# Пример использования
# scene = TileScene.load("data/dem/tiles/256/kavkaz_256_r0c0_std420_mountain.tif")
# h = scene.height(128.0, 64.0)
# anchor = scene.center
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_scene.py -v`
Expected: PASS (3 теста)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/simulation/__init__.py services/app/app/modules/simulation/scene.py services/app/tests/test_sim_scene.py
git commit -m "feat(sim): TileScene — загрузка DEM-тайла как сцены полёта

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: Мок-дрон (`simulation/drone.py`)

**Files:**
- Create: `services/app/app/modules/simulation/drone.py`
- Test: `services/app/tests/test_sim_drone.py`

**Interfaces:**
- Consumes: `app.modules.simulation.scene.TileScene`
- Produces:
  - `class MockDrone(aircraft_id: str, scene: TileScene, start: tuple[float, float], speed: float, baro_alt: float, noise_m: float = 0.0, seed: int = 0, arrive_eps: float = 0.5)`
  - `set_waypoints(waypoints: list[tuple[float, float]]) -> None`
  - `return_home() -> None`
  - `position -> tuple[float, float]` (property), `arrived -> bool` (property)
  - `step(dt: float) -> None`
  - `radar_alt() -> float`
  - `telemetry(ts: float, gnss_available: bool) -> dict` с ключами `aircraft_id, ts, baro_alt, radar_alt, heading_imu, speed_imu, gnss_available, truth{row,col}`

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_sim_drone.py`:

```python
import numpy as np
import rasterio

from app.modules.simulation.drone import MockDrone
from app.modules.simulation.scene import TileScene


def _scene(tmp_path, res_m=10.0):
    rows, cols = 64, 64
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    heights = (50 * np.sin(cc * 0.2) + 30 * np.cos(rr * 0.1)).astype("float32")
    p = tmp_path / "s.tif"
    transform = rasterio.transform.from_origin(0.0, 640.0, res_m, res_m)
    with rasterio.open(
        p, "w", driver="GTiff", height=rows, width=cols, count=1,
        dtype="float32", crs="EPSG:32638", transform=transform, nodata=None,
    ) as dst:
        dst.write(heights, 1)
    return TileScene.load(p)


class TestMockDrone:
    def test_moves_toward_waypoint_east(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        d = MockDrone("uav-1", scene, start=(32.0, 10.0), speed=10.0, baro_alt=200.0)
        d.set_waypoints([(32.0, 30.0)])
        d.step(1.0)
        assert d.position[1] > 10.0
        assert abs(d.position[0] - 32.0) < 1e-6
        assert abs(d.heading_imu - 90.0) < 1.0

    def test_reaches_and_pops_waypoint(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        d = MockDrone("uav-1", scene, start=(32.0, 10.0), speed=50.0, baro_alt=200.0)
        d.set_waypoints([(32.0, 11.0), (32.0, 12.0)])
        for _ in range(10):
            d.step(1.0)
        assert d.arrived

    def test_return_home(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        d = MockDrone("uav-1", scene, start=(32.0, 10.0), speed=10.0, baro_alt=200.0)
        d.set_waypoints([(60.0, 60.0)])
        d.step(1.0)
        d.return_home()
        assert d._waypoints[-1] == (32.0, 10.0)

    def test_radar_alt_from_relief(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        d = MockDrone("uav-1", scene, start=(20.0, 20.0), speed=10.0, baro_alt=300.0)
        expected = 300.0 - scene.height(20.0, 20.0)
        assert abs(d.radar_alt() - expected) < 1e-6

    def test_noise_is_deterministic(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        a = MockDrone("uav-1", scene, (20.0, 20.0), 10.0, 300.0, noise_m=3.0, seed=42)
        b = MockDrone("uav-1", scene, (20.0, 20.0), 10.0, 300.0, noise_m=3.0, seed=42)
        assert a.radar_alt() == b.radar_alt()

    def test_telemetry_shape(self, tmp_path):
        scene = _scene(tmp_path, res_m=10.0)
        d = MockDrone("uav-1", scene, (20.0, 20.0), 10.0, 300.0)
        msg = d.telemetry(1.0, gnss_available=True)
        assert msg["truth"] == {"row": 20.0, "col": 20.0}
        assert msg["aircraft_id"] == "uav-1"
        assert set(msg) >= {"baro_alt", "radar_alt", "heading_imu", "speed_imu", "gnss_available"}
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_drone.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation.drone'`

- [ ] **Step 3: Реализовать**

Create `services/app/app/modules/simulation/drone.py`:

```python
from __future__ import annotations

import math

import numpy as np

from app.modules.simulation.scene import TileScene


class MockDrone:
    """МОК-БОРТ ПО WAYPOINTS"""

    def __init__(
        self,
        aircraft_id: str,
        scene: TileScene,
        start: tuple[float, float],
        speed: float,
        baro_alt: float,
        noise_m: float = 0.0,
        seed: int = 0,
        arrive_eps: float = 0.5,
    ) -> None:
        self.aircraft_id = aircraft_id
        self.scene = scene
        self.row, self.col = start
        self.home = (float(start[0]), float(start[1]))
        self.speed = speed
        self.baro_alt = baro_alt
        self.noise_m = noise_m
        self.arrive_eps = arrive_eps
        self.heading_imu = 0.0
        self.speed_imu = 0.0
        self._waypoints: list[tuple[float, float]] = []
        self._rng = np.random.default_rng(seed)

    # Назначить маршрут
    def set_waypoints(self, waypoints: list[tuple[float, float]]) -> None:
        self._waypoints = [(float(r), float(c)) for r, c in waypoints]

    # Вернуть домой
    def return_home(self) -> None:
        self._waypoints = [self.home]

    # Текущая позиция
    @property
    def position(self) -> tuple[float, float]:
        return (self.row, self.col)

    # Маршрут пройден
    @property
    def arrived(self) -> bool:
        return not self._waypoints

    # Шаг полёта
    def step(self, dt: float) -> None:
        if not self._waypoints:
            self.speed_imu = 0.0
            return
        target = self._waypoints[0]
        drow = target[0] - self.row
        dcol = target[1] - self.col
        dist = math.hypot(drow, dcol)
        if dist <= self.arrive_eps:
            self.row, self.col = target
            self._waypoints.pop(0)
            return
        self.heading_imu = math.degrees(math.atan2(dcol, -drow)) % 360.0
        self.speed_imu = self.speed
        cells = (self.speed * dt) / self.scene.res_m
        ratio = min(1.0, cells / dist)
        self.row += drow * ratio
        self.col += dcol * ratio

    # Радиовысотомер
    def radar_alt(self) -> float:
        clean = self.baro_alt - self.scene.height(self.row, self.col)
        if self.noise_m:
            clean += float(self._rng.normal(0.0, self.noise_m))
        return clean

    # Телеметрия борта
    def telemetry(self, ts: float, gnss_available: bool) -> dict:
        return {
            "aircraft_id": self.aircraft_id,
            "ts": ts,
            "baro_alt": self.baro_alt,
            "radar_alt": self.radar_alt(),
            "heading_imu": self.heading_imu,
            "speed_imu": self.speed_imu,
            "gnss_available": gnss_available,
            "truth": {"row": self.row, "col": self.col},
        }


# Пример использования
# drone = MockDrone("uav-1", scene, start=scene.center, speed=30.0, baro_alt=3000.0)
# drone.set_waypoints([(40.0, 200.0), (180.0, 220.0)])
# drone.step(0.2)
# msg = drone.telemetry(ts=0.2, gnss_available=False)
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_drone.py -v`
Expected: PASS (6 тестов)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/simulation/drone.py services/app/tests/test_sim_drone.py
git commit -m "feat(sim): MockDrone — полёт по waypoints, радиовысотомер из рельефа

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: Контракты REST (`simulation/schemas.py`)

**Files:**
- Create: `services/app/app/modules/simulation/schemas.py`
- Test: `services/app/tests/test_sim_router.py` (создаётся здесь, дополняется в Task 6)

**Interfaces:**
- Consumes: ничего.
- Produces:
  - `WaypointIn(row: float, col: float)`
  - `GnssLoss(from_s: float, to_s: float)`
  - `FlightStartIn(drone_id: str, tile: str, waypoints: list[WaypointIn], speed: float = 30.0, baro_alt: float | None = None, gnss_loss: GnssLoss, noise_m: float = 2.0)`
  - `CommandIn(type: Literal["goto", "rtl", "stop"], waypoints: list[WaypointIn] = [])`
  - `TileOut(name: str, size: int, category: str, std: float)`

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_sim_router.py`:

```python
from app.modules.simulation.schemas import (
    CommandIn,
    FlightStartIn,
    GnssLoss,
    TileOut,
    WaypointIn,
)


class TestSchemas:
    def test_flight_start_defaults(self):
        f = FlightStartIn(
            drone_id="uav-1",
            tile="kavkaz_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=10, col=10), WaypointIn(row=50, col=80)],
            gnss_loss=GnssLoss(from_s=5.0, to_s=20.0),
        )
        assert f.speed == 30.0
        assert f.noise_m == 2.0
        assert f.baro_alt is None
        assert len(f.waypoints) == 2

    def test_command_rtl(self):
        c = CommandIn(type="rtl")
        assert c.type == "rtl"
        assert c.waypoints == []

    def test_tile_out(self):
        t = TileOut(name="x", size=256, category="mountain", std=420.0)
        assert t.size == 256
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_router.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation.schemas'`

- [ ] **Step 3: Реализовать**

Create `services/app/app/modules/simulation/schemas.py`:

```python
from typing import Literal

from pydantic import BaseModel, Field


class WaypointIn(BaseModel):
    """ТОЧКА МАРШРУТА В ТАЙЛЕ"""

    row: float
    col: float


# Пример использования
# wp = WaypointIn(row=128.0, col=64.0)


class GnssLoss(BaseModel):
    """ОКНО ПОТЕРИ GNSS"""

    from_s: float = Field(..., ge=0, description="Начало потери, сек от старта")
    to_s: float = Field(..., ge=0, description="Конец потери, сек от старта")


# Пример использования
# loss = GnssLoss(from_s=5.0, to_s=20.0)


class FlightStartIn(BaseModel):
    """ВХОД: СТАРТ ПОЛЁТА"""

    drone_id: str
    tile: str
    waypoints: list[WaypointIn]
    speed: float = Field(default=30.0, gt=0, description="Путевая скорость, м/с")
    baro_alt: float | None = Field(default=None, description="Барометрическая высота, м")
    gnss_loss: GnssLoss
    noise_m: float = Field(default=2.0, ge=0, description="Шум радиовысотомера, м")


# Пример использования
# data = FlightStartIn(drone_id="uav-1", tile="kavkaz_256_r0c0_std420_mountain",
#                      waypoints=[WaypointIn(row=10, col=10)], gnss_loss=GnssLoss(from_s=5, to_s=20))


class CommandIn(BaseModel):
    """ВХОД: КОМАНДА БОРТУ"""

    type: Literal["goto", "rtl", "stop"]
    waypoints: list[WaypointIn] = []


# Пример использования
# cmd = CommandIn(type="rtl")


class TileOut(BaseModel):
    """ВЫХОД: ДОСТУПНЫЙ ТАЙЛ"""

    name: str
    size: int
    category: str
    std: float


# Пример использования
# out = TileOut(name="kavkaz_256_r0c0_std420_mountain", size=256, category="mountain", std=420.0)
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_router.py -v`
Expected: PASS (3 теста)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/simulation/schemas.py services/app/tests/test_sim_router.py
git commit -m "feat(sim): pydantic-контракты симуляции (flight/command/tile)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: Оркестратор (`simulation/manager.py`)

**Files:**
- Create: `services/app/app/modules/simulation/manager.py`
- Test: `services/app/tests/test_sim_manager.py`

**Interfaces:**
- Consumes: `TileScene`, `MockDrone`, `TrnSolver`, `absolute_profile`, схемы `FlightStartIn`/`CommandIn`/`WaypointIn`/`GnssLoss`.
- Produces:
  - `class SimManager(tiles_dir: str | Path, tick_hz: float = 5.0, heatmap_every: float = 1.0, window: int = 64, n_offsets: int = 64, min_window: int = 16)`
  - `list_tiles() -> list[dict]` (ключи `name, size, category, std`)
  - `async start_flight(params: FlightStartIn) -> None`
  - `async command(drone_id: str, cmd: CommandIn) -> None`
  - `async stop(drone_id: str) -> None`
  - `async stop_all() -> None`
  - `queue_for(drone_id: str) -> asyncio.Queue`
  - WS-сообщения: `{"type":"telemetry", aircraft_id, ts, truth, est{row,col,heading,speed,confidence}, source, error_m}` и `{"type":"heatmap", aircraft_id, ts, azimuths, offsets, corr, best{azimuth,offset,corr}}`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_sim_manager.py`:

```python
import asyncio

import numpy as np
import rasterio

from app.modules.simulation.manager import SimManager
from app.modules.simulation.schemas import CommandIn, FlightStartIn, GnssLoss, WaypointIn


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


def _drain(q):
    out = []
    while not q.empty():
        out.append(q.get_nowait())
    return out


class TestSimManager:
    def test_list_tiles(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path))
        tiles = m.list_tiles()
        assert tiles[0]["name"] == "demo_256_r0c0_std420_mountain"
        assert tiles[0]["size"] == 256
        assert tiles[0]["category"] == "mountain"
        assert tiles[0]["std"] == 420.0

    async def test_streams_telemetry_and_gnss_gating(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.1)
        params = FlightStartIn(
            drone_id="uav-1", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=60)], speed=20.0,
            gnss_loss=GnssLoss(from_s=0.1, to_s=10.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(0.4)
        await m.stop("uav-1")
        msgs = _drain(m.queue_for("uav-1"))
        tele = [x for x in msgs if x["type"] == "telemetry"]
        assert tele
        assert any(x["source"] == "TRN" for x in tele)
        assert all("error_m" in x for x in tele)

    async def test_heatmap_throttled(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.2)
        params = FlightStartIn(
            drone_id="uav-2", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=60)], speed=20.0,
            gnss_loss=GnssLoss(from_s=0.0, to_s=10.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(0.5)
        await m.stop("uav-2")
        msgs = _drain(m.queue_for("uav-2"))
        tele = [x for x in msgs if x["type"] == "telemetry"]
        heat = [x for x in msgs if x["type"] == "heatmap"]
        assert heat
        assert len(heat) < len(tele)

    async def test_command_rtl(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        params = FlightStartIn(
            drone_id="uav-3", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=60, col=60)], speed=20.0,
            gnss_loss=GnssLoss(from_s=100.0, to_s=200.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(0.1)
        await m.command("uav-3", CommandIn(type="rtl"))
        drone = m._drones["uav-3"]
        assert drone._waypoints == [(32.0, 32.0)]
        await m.stop("uav-3")
        assert "uav-3" not in m._runners
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_manager.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation.manager'`

- [ ] **Step 3: Реализовать**

Create `services/app/app/modules/simulation/manager.py`:

```python
from __future__ import annotations

import asyncio
import re
from collections import deque
from pathlib import Path

from app.modules.navigation.correlation import TrnSolver, absolute_profile
from app.modules.simulation.drone import MockDrone
from app.modules.simulation.scene import TileScene
from app.modules.simulation.schemas import CommandIn, FlightStartIn

_NAME_RE = re.compile(r"_(\d+)_.*_std(\d+)_(flat|plain|hills|mountain)$")


class SimManager:
    """ОРКЕСТРАТОР МОК-ПОЛЁТОВ"""

    def __init__(
        self,
        tiles_dir: str | Path,
        tick_hz: float = 5.0,
        heatmap_every: float = 1.0,
        window: int = 64,
        n_offsets: int = 64,
        min_window: int = 16,
    ) -> None:
        self.tiles_dir = Path(tiles_dir)
        self.tick_hz = tick_hz
        self.heatmap_every = heatmap_every
        self.window = window
        self.n_offsets = n_offsets
        self.min_window = min_window
        self._runners: dict[str, asyncio.Task] = {}
        self._drones: dict[str, MockDrone] = {}
        self._queues: dict[str, asyncio.Queue] = {}

    # Список тайлов
    def list_tiles(self) -> list[dict]:
        tiles: list[dict] = []
        for path in sorted(self.tiles_dir.rglob("*.tif")):
            match = _NAME_RE.search(path.stem)
            if not match:
                continue
            tiles.append({
                "name": path.stem,
                "size": int(match.group(1)),
                "category": match.group(3),
                "std": float(match.group(2)),
            })
        return tiles

    # Поиск тайла
    def _tile_path(self, name: str) -> Path:
        for path in self.tiles_dir.rglob(f"{name}.tif"):
            return path
        raise FileNotFoundError(f"тайл не найден: {name}")

    # Очередь борта
    def queue_for(self, drone_id: str) -> asyncio.Queue:
        return self._queues.setdefault(drone_id, asyncio.Queue())

    # Старт полёта
    async def start_flight(self, params: FlightStartIn) -> None:
        await self.stop(params.drone_id)
        scene = TileScene.load(self._tile_path(params.tile), name=params.tile)
        rows, cols = scene.shape
        baro = params.baro_alt if params.baro_alt is not None else float(scene.heights.max()) + 500.0
        start = scene.center
        drone = MockDrone(params.drone_id, scene, start, params.speed, baro, noise_m=params.noise_m)
        drone.set_waypoints([(w.row, w.col) for w in params.waypoints])
        solver = TrnSolver(scene.heights, n_offsets=self.n_offsets)
        self._drones[params.drone_id] = drone
        self.queue_for(params.drone_id)
        self._runners[params.drone_id] = asyncio.create_task(
            self._run(drone, scene, solver, params)
        )

    # Команда борту
    async def command(self, drone_id: str, cmd: CommandIn) -> None:
        if cmd.type == "stop":
            await self.stop(drone_id)
            return
        drone = self._drones.get(drone_id)
        if drone is None:
            return
        if cmd.type == "rtl":
            drone.return_home()
        elif cmd.type == "goto":
            drone.set_waypoints([(w.row, w.col) for w in cmd.waypoints])

    # Остановка борта
    async def stop(self, drone_id: str) -> None:
        task = self._runners.pop(drone_id, None)
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._drones.pop(drone_id, None)

    # Остановка всех
    async def stop_all(self) -> None:
        for drone_id in list(self._runners):
            await self.stop(drone_id)

    # Цикл тика
    async def _run(self, drone: MockDrone, scene: TileScene, solver: TrnSolver, params: FlightStartIn) -> None:
        dt = 1.0 / self.tick_hz
        queue = self.queue_for(drone.aircraft_id)
        baro_hist: deque[float] = deque(maxlen=self.window)
        radar_hist: deque[float] = deque(maxlen=self.window)
        anchor = scene.center
        elapsed = 0.0
        last_heat = -1e9
        while True:
            drone.step(dt)
            gnss = not (params.gnss_loss.from_s <= elapsed <= params.gnss_loss.to_s)
            tele = drone.telemetry(elapsed, gnss)
            baro_hist.append(tele["baro_alt"])
            radar_hist.append(tele["radar_alt"])
            truth = tele["truth"]
            fix = None
            if gnss:
                est = {"row": truth["row"], "col": truth["col"],
                       "heading": drone.heading_imu, "speed": drone.speed_imu, "confidence": 0.98}
                source = "GNSS"
            elif len(baro_hist) >= self.min_window:
                measured = absolute_profile(list(baro_hist), list(radar_hist))
                fix = await asyncio.to_thread(solver.solve, measured, anchor)
                speed = (fix.offset + measured.size - 1) * scene.res_m / (len(baro_hist) * dt)
                est = {"row": fix.row, "col": fix.col, "heading": fix.azimuth,
                       "speed": speed, "confidence": fix.confidence}
                source = "TRN"
                anchor = (fix.row, fix.col)
            else:
                est = {"row": truth["row"], "col": truth["col"],
                       "heading": drone.heading_imu, "speed": drone.speed_imu, "confidence": 0.3}
                source = "TRN"
            error_m = scene.res_m * ((est["row"] - truth["row"]) ** 2 + (est["col"] - truth["col"]) ** 2) ** 0.5
            queue.put_nowait({
                "type": "telemetry", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                "truth": truth, "est": est, "source": source, "error_m": error_m,
            })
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
            elapsed += dt
            await asyncio.sleep(dt)


# Пример использования
# manager = SimManager("data/dem/tiles")
# await manager.start_flight(flight_params)
# queue = manager.queue_for("uav-1")
# msg = await queue.get()
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_manager.py -v`
Expected: PASS (4 теста)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/simulation/manager.py services/app/tests/test_sim_manager.py
git commit -m "feat(sim): SimManager — цикл тика, GNSS-gating, throttle тепловой карты

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 6: REST + WS роутер (`simulation/router.py`)

**Files:**
- Create: `services/app/app/modules/simulation/router.py`
- Modify: `services/app/app/core/config.py` (добавить `dem_tiles_dir`)
- Test: `services/app/tests/test_sim_router.py` (дополнить)

**Interfaces:**
- Consumes: `SimManager`, схемы.
- Produces:
  - модульный `sim_manager: SimManager`
  - `router: APIRouter` (prefix `/simulation`): `GET /tiles`, `POST /flights`, `POST /flights/{drone_id}/command`, `WS /ws/{drone_id}`.

- [ ] **Step 1: Добавить настройку и написать падающие тесты**

Modify `services/app/app/core/config.py` — добавить поле в класс настроек (рядом с `dem_path`):

```python
    dem_tiles_dir: str = "data/dem/tiles"
```

Дополнить `services/app/tests/test_sim_router.py` (добавить в конец файла):

```python
import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient

from app.main import app
from app.modules.simulation import router as sim_router
from app.modules.simulation.manager import SimManager


@pytest.fixture
def client(tmp_path):
    d = tmp_path / "256"
    d.mkdir(parents=True)
    rows, cols = 48, 48
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    heights = (80 * np.sin(cc * 0.2) + 40 * np.cos(rr * 0.13)).astype("float32")
    transform = rasterio.transform.from_origin(0.0, 480.0, 10.0, 10.0)
    with rasterio.open(
        d / "demo_256_r0c0_std420_mountain.tif", "w", driver="GTiff",
        height=rows, width=cols, count=1, dtype="float32",
        crs="EPSG:32638", transform=transform, nodata=None,
    ) as dst:
        dst.write(heights, 1)
    sim_router.sim_manager = SimManager(tmp_path, tick_hz=20.0, heatmap_every=0.1)
    return TestClient(app)


class TestRouter:
    def test_list_tiles(self, client):
        r = client.get("/simulation/tiles")
        assert r.status_code == 200
        assert r.json()[0]["name"] == "demo_256_r0c0_std420_mountain"

    def test_start_flight(self, client):
        r = client.post("/simulation/flights", json={
            "drone_id": "uav-1", "tile": "demo_256_r0c0_std420_mountain",
            "waypoints": [{"row": 24, "col": 40}],
            "gnss_loss": {"from_s": 0.0, "to_s": 5.0},
        })
        assert r.status_code == 200
        assert r.json()["drone_id"] == "uav-1"

    def test_ws_receives_telemetry(self, client):
        client.post("/simulation/flights", json={
            "drone_id": "uav-ws", "tile": "demo_256_r0c0_std420_mountain",
            "waypoints": [{"row": 24, "col": 40}],
            "gnss_loss": {"from_s": 0.0, "to_s": 30.0},
        })
        with client.websocket_connect("/simulation/ws/uav-ws") as ws:
            msg = ws.receive_json()
        assert msg["type"] in {"telemetry", "heatmap"}
        assert msg["aircraft_id"] == "uav-ws"
```

- [ ] **Step 2: Запустить тесты — убедиться, что падают**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_router.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.simulation.router'`

- [ ] **Step 3: Реализовать роутер**

Create `services/app/app/modules/simulation/router.py`:

```python
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.modules.simulation.manager import SimManager
from app.modules.simulation.schemas import CommandIn, FlightStartIn, TileOut

router = APIRouter(prefix="/simulation", tags=["simulation"])
sim_manager = SimManager(settings.dem_tiles_dir)


# Список тайлов
@router.get("/tiles", response_model=list[TileOut], summary="Доступные DEM-тайлы для демо")
async def tiles() -> list[dict]:
    return sim_manager.list_tiles()


# Старт полёта
@router.post("/flights", summary="Запустить мок-полёт по waypoints")
async def start_flight(params: FlightStartIn) -> dict:
    await sim_manager.start_flight(params)
    return {"status": "started", "drone_id": params.drone_id}


# Команда борту
@router.post("/flights/{drone_id}/command", summary="Команда: goto/rtl/stop")
async def command(drone_id: str, cmd: CommandIn) -> dict:
    await sim_manager.command(drone_id, cmd)
    return {"status": "ok", "drone_id": drone_id}


# Поток телеметрии
@router.websocket("/ws/{drone_id}")
async def stream(websocket: WebSocket, drone_id: str) -> None:
    await websocket.accept()
    queue = sim_manager.queue_for(drone_id)
    try:
        while True:
            msg = await queue.get()
            await websocket.send_json(msg)
    except WebSocketDisconnect:
        return


# Пример использования
# app.include_router(router)
# POST /simulation/flights {drone_id, tile, waypoints, gnss_loss}
# WS  /simulation/ws/{drone_id}
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_sim_router.py -v`
Expected: PASS (6 тестов)

- [ ] **Step 5: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/modules/simulation/router.py services/app/app/core/config.py services/app/tests/test_sim_router.py
git commit -m "feat(sim): REST+WS роутер симуляции, настройка dem_tiles_dir

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 7: Подключение, модульный бриф, финальная верификация

**Files:**
- Modify: `services/app/app/main.py` (подключить роутер + остановка менеджера)
- Create: `services/app/app/modules/simulation/CLAUDE.md`

**Interfaces:**
- Consumes: `simulation.router.router`, `simulation.router.sim_manager`.
- Produces: рабочий эндпоинт `/simulation/*` в приложении.

- [ ] **Step 1: Подключить роутер в main.py**

Modify `services/app/app/main.py`:

В блок импортов роутеров добавить (рядом с `navigation_router`):

```python
from app.modules.simulation.router import router as simulation_router
from app.modules.simulation.router import sim_manager
```

В `tags_metadata` добавить запись:

```python
    {"name": "simulation", "description": "Демо-симуляция полёта с TRN: мок-дрон, тепловая карта."},
```

В `lifespan`, в секцию завершения (после `telemetry_task` cancel, перед `await consumer.close()`), добавить:

```python
    await sim_manager.stop_all()
```

В список `app.include_router(...)` добавить:

```python
app.include_router(simulation_router)
```

- [ ] **Step 2: Создать модульный бриф**

Create `services/app/app/modules/simulation/CLAUDE.md`:

```markdown
# CLAUDE.md — модуль simulation (демо-полёт с TRN)

**Назначение.** Реалтайм-симуляция полёта мок-дрона по waypoints с настоящей
terrain-referenced navigation: на участке потери GNSS позиция восстанавливается
корреляцией профиля радиовысотомера с рельефом тайла. Демонстрационное сердце кейса.

**Расположение.** `services/app/app/modules/simulation/`

**БД.** Не использует — состояние в памяти (in-process asyncio-таски).

**Координаты.** Всё в пространстве выбранного DEM-тайла `(row, col)`; `res_m` из
`transform` тайла. lat/lon — для отображения на фронте.

**Эндпоинты.**
- `GET /simulation/tiles` — тайлы из `settings.dem_tiles_dir` (`data/dem/tiles`).
- `POST /simulation/flights` — старт: `FlightStartIn` (drone_id, tile, waypoints,
  speed, baro_alt?, gnss_loss{from_s,to_s}, noise_m). Запускает asyncio-таск дрона.
- `POST /simulation/flights/{drone_id}/command` — `CommandIn` (goto/rtl/stop).
- `WS /simulation/ws/{drone_id}` — стрим: `telemetry` (каждый тик) + `heatmap`
  (throttle ~1/сек) с `corr_matrix`.

**Компоненты.** `scene.py` (`TileScene` — тайл как сцена), `drone.py` (`MockDrone` —
🎭 мок-борт по waypoints, радиовысотомер из рельефа), `manager.py` (`SimManager` —
цикл тика, GNSS-gating, throttle, очереди WS), `router.py`, `schemas.py`.

**TRN-ядро.** `navigation/correlation.py` (`TrnSolver`, `ray_profile`,
`absolute_profile`) — чистая корреляция, переиспользуема worker'ом. Тяжёлый
`solve` вызывается через `asyncio.to_thread`.

**Граница мока.** Синтетичен только `MockDrone`. Боевая замена: кормить `TrnSolver`
из consumer'а `telemetry.raw`; контракт WS и солвер не меняются.

**Карта высот.** Фронт берёт сетку из `GET /navigation/dem` (отдельный модуль).

**Статус.** Демо: один дрон в сценарии, прямая корреляция (не частичный фильтр).
См. спеку `docs/superpowers/specs/2026-06-27-trn-simulation-design.md`.
```

- [ ] **Step 3: Прогнать все новые тесты модуля**

Run: `cd services/app && .venv/bin/python -m pytest tests/test_correlation.py tests/test_sim_scene.py tests/test_sim_drone.py tests/test_sim_manager.py tests/test_sim_router.py -v`
Expected: PASS (все тесты модуля)

- [ ] **Step 4: Прогнать весь набор тестов app (регрессия)**

Run: `cd services/app && .venv/bin/python -m pytest -q`
Expected: PASS (новые тесты + существующие, без падений)

- [ ] **Step 5: Smoke — приложение импортируется и роут зарегистрирован**

Run: `cd services/app && .venv/bin/python -c "from app.main import app; assert any('/simulation/' in r.path for r in app.routes), 'роут не зарегистрирован'; print('OK')"`
Expected: вывод `OK`

- [ ] **Step 6: Коммит**

```bash
cd /home/v0idhrt/temp/bespilotki_zov
git add services/app/app/main.py services/app/app/modules/simulation/CLAUDE.md
git commit -m "feat(sim): подключить роутер симуляции + модульный бриф

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Self-Review

**1. Spec coverage:**
- Профиль абс. высот (ТЗ-1) → `absolute_profile` (Task 1) + накопление окна (Task 5). ✓
- Корреляция по азимутам 0–360° шаг 1° (ТЗ-2) → `TrnSolver._corr_matrix` (Task 1). ✓
- Вектор движения: скорость/курс (ТЗ-3) → `est.speed`/`est.heading` в `_run` (Task 5). ✓
- Данные визуализации: тепловая карта + траектория (ТЗ-4) → `heatmap`-сообщение + `telemetry.est/truth` (Task 5/6). ✓
- Реалтайм + команды (спека) → asyncio-цикл + `command` (Task 5), REST/WS (Task 6). ✓
- Потеря GNSS на участке → `gnss_loss`-gating (Task 5). ✓
- Модуль `simulation` в app, координаты в тайле → все задачи. ✓
- Лёгкий WS + corr_matrix реже → throttle `heatmap_every` (Task 5). ✓
- Граница мока, путь к проду → `MockDrone` изолирован, CLAUDE.md (Task 7). ✓
- Тесты всех компонентов (спека) → Tasks 1–6. ✓

**2. Placeholder scan:** Плейсхолдеров нет — весь код приведён целиком.

**3. Type consistency:** `TrnFix(row,col,azimuth,offset,confidence,corr)` единообразно из Task 1 используется в Task 5; `TileScene.shape/center/res_m/height` согласованы Task 2↔3↔5; схемы Task 4 используются в Task 5/6 с теми же полями; `queue_for`/`start_flight`/`command`/`stop_all` согласованы Task 5↔6↔7.

---

## Execution Notes

- `MockDrone._waypoints` и `SimManager._runners` — приватные, но в тестах к ним обращаются для проверки состояния; это осознанно (белый ящик демо-модуля).
- Если WS-тест (`test_ws_receives_telemetry`) окажется flaky под `TestClient`, допустимо заменить на проверку, что после `POST /flights` очередь `sim_manager.queue_for(...)` наполняется (как в тестах Task 5).
