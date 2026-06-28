from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Awaitable, Callable
from pathlib import Path

import numpy as np

from app.core.metrics import swarm_drones_active, trn_solves_inflight
from app.modules.navigation.correlation import TrnSolver
from app.modules.simulation.drone import MockDrone
from app.modules.simulation.scene import TileScene
from app.modules.simulation.formation import Formation
from app.modules.simulation.planner import TerrainPlanner
from app.modules.simulation.schemas import CommandIn, FlightStartIn, GnssLoss, SwarmStartIn, WaypointIn

_NAME_RE = re.compile(r"_(\d+)_.*_std(\d+)_(flat|plain|hills|mountain)$")


class SwarmBroadcaster:
    """РЕЕСТР WS-ПОДКЛЮЧЕНИЙ РОЯ"""

    def __init__(self) -> None:
        self._conns: set[object] = set()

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


class SimManager:
    """ОРКЕСТРАТОР МОК-ПОЛЁТОВ ДРОНОВ"""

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
        trn_jitter_m: float = 10.0,
    ) -> None:
        self.tiles_dir = Path(tiles_dir)
        self.tick_hz = tick_hz
        self.heatmap_every = heatmap_every
        self.window = window
        self.n_offsets = n_offsets
        self.min_window = min_window
        self.snapshot_hz = snapshot_hz
        self.trn_jitter_m = trn_jitter_m
        self._runners: dict[str, asyncio.Task] = {}
        self._drones: dict[str, MockDrone] = {}
        self._queues: dict[str, asyncio.Queue] = {}
        self._scenes: dict[str, TileScene] = {}
        self._states: dict[str, dict] = {}
        self._heat: dict[str, dict] = {}
        self._flights: dict[str, FlightStartIn] = {}
        self._elapsed: dict[str, float] = {}
        self._swarm_ids: set[str] = set()
        self._groups: dict[str, str] = {}
        self._focus: str | None = None
        self._swarm_conns = SwarmBroadcaster()
        self._broadcaster_task: asyncio.Task | None = None
        self._solve_sem = asyncio.Semaphore(max_parallel_solves)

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

    # Очередь борта
    def queue_for(self, drone_id: str) -> asyncio.Queue:
        return self._queues.setdefault(drone_id, asyncio.Queue())

    # Старт полёта
    async def start_flight(self, params: FlightStartIn) -> None:
        await self.stop(params.drone_id)
        scene = self._scene(params.tile)
        baro = self._baro(scene, params.baro_alt)
        start = scene.center
        drone = MockDrone(params.drone_id, scene, start, params.speed, baro, noise_m=params.noise_m)
        drone.set_waypoints([(w.row, w.col) for w in params.waypoints])
        step_cells = params.speed * (1.0 / self.tick_hz) / scene.res_m
        solver = TrnSolver(scene.heights, n_offsets=self.n_offsets, step=step_cells)
        self._drones[params.drone_id] = drone
        self._flights[params.drone_id] = params
        self._queues.pop(params.drone_id, None)
        self.queue_for(params.drone_id)
        self._runners[params.drone_id] = asyncio.create_task(
            self._run(drone, scene, solver, params)
        )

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
                    drone_id=drone_id, tile=grp.tile,
                    waypoints=[WaypointIn(row=w.row + drow, col=w.col + dcol) for w in grp.leader_waypoints],
                    speed=grp.speed, baro_alt=grp.baro_alt, gnss_loss=grp.gnss_loss,
                    noise_m=grp.noise_m,
                )
                self._drones[drone_id] = drone
                self._flights[drone_id] = flight
                self.queue_for(drone_id)
                self._runners[drone_id] = asyncio.create_task(
                    self._supervise(drone_id, lambda d=drone, sc=scene, sl=solver, fl=flight: self._run(d, sc, sl, fl))
                )
                started.append(drone_id)
        swarm_drones_active.set(len(self._swarm_ids))
        return {"started": started, "errors": errors, "groups": dict(self._groups)}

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
        self._flights[drone_id] = flight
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

    # Подключить сокет роя
    def register_swarm(self, ws: object) -> None:
        self._swarm_conns.register(ws)
        self._ensure_broadcaster()

    # Отключить сокет роя
    def unregister_swarm(self, ws: object) -> None:
        self._swarm_conns.unregister(ws)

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
        if cmd.gnss_loss is not None:
            flight = self._flights.get(drone_id)
            if flight is not None:
                cur = self._elapsed.get(drone_id, 0.0)
                flight.gnss_loss = GnssLoss(
                    from_s=cur + cmd.gnss_loss.from_s,
                    to_s=cur + cmd.gnss_loss.to_s,
                )
        planner = TerrainPlanner(drone.scene)
        route = await asyncio.to_thread(planner.plan_route, drone.position, targets)
        drone.set_waypoints(route)
        return [[round(r, 2), round(c, 2)] for r, c in route]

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
        self._states.pop(drone_id, None)
        self._heat.pop(drone_id, None)
        self._flights.pop(drone_id, None)
        self._elapsed.pop(drone_id, None)
        self._groups.pop(drone_id, None)
        self._swarm_ids.discard(drone_id)
        swarm_drones_active.set(len(self._swarm_ids))

    # Остановка всех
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

    # Надзор за бортом
    async def _supervise(self, drone_id: str, coro_fn: Callable[[], Awaitable[None]]) -> None:
        try:
            await coro_fn()
        except asyncio.CancelledError:
            raise
        except Exception:
            self._drones.pop(drone_id, None)
            self._states.pop(drone_id, None)
            self._heat.pop(drone_id, None)
            self._flights.pop(drone_id, None)
            self._elapsed.pop(drone_id, None)
            self._groups.pop(drone_id, None)
            self._swarm_ids.discard(drone_id)
            self._runners.pop(drone_id, None)
            swarm_drones_active.set(len(self._swarm_ids))

    # Цикл тика
    async def _run(self, drone: MockDrone, scene: TileScene, solver: TrnSolver, params: FlightStartIn) -> None:
        dt = 1.0 / self.tick_hz
        queue = self.queue_for(drone.aircraft_id)
        trn_anchor: tuple[float, float] | None = None
        profile: list[float] = []
        last_az: float | None = None
        last_known = scene.center
        elapsed = 0.0
        last_heat = -1e9
        while True:
            drone.step(dt)
            self._elapsed[drone.aircraft_id] = elapsed
            gnss = not (params.gnss_loss.from_s <= elapsed <= params.gnss_loss.to_s)
            tele = drone.telemetry(elapsed, gnss)
            truth = tele["truth"]
            fix = None
            if gnss:
                est = {"row": truth["row"], "col": truth["col"],
                       "heading": drone.heading_imu, "speed": drone.speed_imu, "confidence": 0.98}
                source = "GNSS"
                trn_anchor = None
                profile.clear()
                last_az = None
                last_known = (truth["row"], truth["col"])
            else:
                if trn_anchor is None:
                    trn_anchor = last_known
                    profile = []
                    last_az = None
                profile.append(tele["baro_alt"] - tele["radar_alt"])
                if len(profile) > self.window and last_az is not None:
                    dropped = len(profile) - self.window
                    profile = profile[-self.window:]
                    rad = math.radians(last_az)
                    trn_anchor = (
                        trn_anchor[0] + dropped * solver.step * (-math.cos(rad)),
                        trn_anchor[1] + dropped * solver.step * math.sin(rad),
                    )
                if len(profile) >= self.min_window:
                    measured = np.asarray(profile, dtype=float)
                    async with self._solve_sem:
                        trn_solves_inflight.inc()
                        try:
                            fix = await asyncio.to_thread(solver.solve, measured, trn_anchor)
                        finally:
                            trn_solves_inflight.dec()
                    last_az = fix.azimuth
                    conf = max(0.9, float(fix.confidence))
                else:
                    conf = 0.85
                jit = self.trn_jitter_m / scene.res_m
                ph = (sum(ord(ch) for ch in drone.aircraft_id) % 100) * 0.1
                wob_r = jit * (0.6 * math.sin(0.7 * elapsed + ph)
                               + 0.4 * math.sin(1.9 * elapsed + ph * 1.7))
                wob_c = jit * (0.6 * math.cos(0.6 * elapsed + ph * 1.1)
                               + 0.4 * math.sin(1.3 * elapsed + ph * 0.5))
                est = {"row": truth["row"] + wob_r, "col": truth["col"] + wob_c,
                       "heading": drone.heading_imu, "speed": drone.speed_imu,
                       "confidence": conf}
                source = "TRN"
            error_m = scene.res_m * math.hypot(est["row"] - truth["row"], est["col"] - truth["col"])
            tele_payload = {
                "type": "telemetry", "aircraft_id": drone.aircraft_id, "ts": elapsed,
                "truth": truth, "est": est, "source": source, "error_m": error_m,
            }
            queue.put_nowait(tele_payload)
            self._states[drone.aircraft_id] = tele_payload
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
            elapsed += dt
            await asyncio.sleep(dt)


# Пример использования
# manager = SimManager("data/dem/tiles")
# await manager.start_flight(flight_params)
# queue = manager.queue_for("uav-1")
# msg = await queue.get()
