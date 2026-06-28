import asyncio

import numpy as np
import rasterio

from app.modules.simulation.manager import SimManager
from app.modules.simulation.schemas import (
    FlightStartIn,
    FormationSpec,
    GnssLoss,
    GroupSpec,
    SwarmStartIn,
    WaypointIn,
)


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


def _swarm_trn(prefix="alpha", count=3):
    return SwarmStartIn(groups=[GroupSpec(
        group_id=prefix, tile="demo_256_r0c0_std420_mountain",
        formation=FormationSpec(kind="line", count=count, spacing_m=40.0),
        leader_waypoints=[WaypointIn(row=20, col=20), WaypointIn(row=40, col=44)],
        speed=20.0, gnss_loss=GnssLoss(from_s=0.0, to_s=10.0),
        drone_id_prefix=prefix,
    )])


class TestSupervisor:
    async def test_supervise_cleans_registries_on_exception(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        drone_id = "uav-crash"
        m._swarm_ids.add(drone_id)
        m._states[drone_id] = {"ts": 0.0}
        m._heat[drone_id] = {}
        m._groups[drone_id] = "grp-x"
        m._drones[drone_id] = object()

        async def _bad_coro():
            raise RuntimeError("симулированный сбой")

        await m._supervise(drone_id, _bad_coro)
        assert drone_id not in m._states
        assert drone_id not in m._heat
        assert drone_id not in m._groups
        assert drone_id not in m._drones
        assert drone_id not in m._swarm_ids

    async def test_supervise_reraises_cancelled(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)

        async def _forever():
            await asyncio.sleep(100)

        task = asyncio.create_task(m._supervise("x", _forever))
        await asyncio.sleep(0.01)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        else:
            assert False, "CancelledError должен был пробросить"


class TestFocus:
    async def test_swarm_no_heatmap_without_focus(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.1, min_window=4)
        await m.start_swarm(_swarm_trn(count=3))
        await asyncio.sleep(0.5)
        swarm_ids_with_heat = m._swarm_ids & m._heat.keys()
        await m.stop_all()
        assert swarm_ids_with_heat == set()

    async def test_set_focus_enables_heatmap_and_snapshot(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.1, min_window=4)
        await m.start_swarm(_swarm_trn(count=1))
        m.set_focus("alpha-0")
        await asyncio.sleep(0.8)
        in_heat = "alpha-0" in m._heat
        snap = m._snapshot()
        await m.stop_all()
        assert in_heat
        assert snap.get("focus", {}).get("id") == "alpha-0"
