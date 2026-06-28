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
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.1, min_window=4)
        params = FlightStartIn(
            drone_id="uav-1", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=60)], speed=20.0,
            gnss_loss=GnssLoss(from_s=0.1, to_s=10.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(0.6)
        await m.stop("uav-1")
        msgs = _drain(m.queue_for("uav-1"))
        tele = [x for x in msgs if x["type"] == "telemetry"]
        assert tele
        assert any(x["source"] == "TRN" for x in tele)
        assert all("error_m" in x for x in tele)

    async def test_heatmap_throttled(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0, heatmap_every=0.2, min_window=4)
        params = FlightStartIn(
            drone_id="uav-2", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=60)], speed=20.0,
            gnss_loss=GnssLoss(from_s=0.0, to_s=10.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(0.6)
        await m.stop("uav-2")
        msgs = _drain(m.queue_for("uav-2"))
        tele = [x for x in msgs if x["type"] == "telemetry"]
        heat = [x for x in msgs if x["type"] == "heatmap"]
        assert heat
        assert len(heat) < len(tele)

    async def test_trn_bounded_error(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=5.0, heatmap_every=10.0, min_window=4)
        params = FlightStartIn(
            drone_id="uav-trn", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=60)], speed=100.0, noise_m=0.0,
            gnss_loss=GnssLoss(from_s=0.1, to_s=20.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(2.4)
        await m.stop("uav-trn")
        msgs = _drain(m.queue_for("uav-trn"))
        trn = [
            x for x in msgs
            if x["type"] == "telemetry" and x["source"] == "TRN" and x["est"]["confidence"] > 0.3
        ]
        assert trn
        errors = [x["error_m"] for x in trn]
        assert max(errors) < 1.5 * 10.0

    async def test_trn_window_overflow_anchor_advance(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=5.0, heatmap_every=10.0,
                       window=6, min_window=4)
        params = FlightStartIn(
            drone_id="uav-ovf", tile="demo_256_r0c0_std420_mountain",
            waypoints=[WaypointIn(row=32, col=62)], speed=50.0, noise_m=0.0,
            gnss_loss=GnssLoss(from_s=0.1, to_s=20.0),
        )
        await m.start_flight(params)
        await asyncio.sleep(4.0)
        await m.stop("uav-ovf")
        msgs = _drain(m.queue_for("uav-ovf"))
        trn = [
            x for x in msgs
            if x["type"] == "telemetry" and x["source"] == "TRN" and x["est"]["confidence"] > 0.3
        ]
        assert len(trn) > 6
        errors = [x["error_m"] for x in trn]
        assert max(errors) < 3 * 10.0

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

    async def test_stop_all(self, tmp_path):
        m = SimManager(_tiles_dir(tmp_path), tick_hz=20.0)
        for drone_id in ("uav-4", "uav-5"):
            await m.start_flight(FlightStartIn(
                drone_id=drone_id, tile="demo_256_r0c0_std420_mountain",
                waypoints=[WaypointIn(row=40, col=40)], speed=20.0,
                gnss_loss=GnssLoss(from_s=100.0, to_s=200.0),
            ))
        await asyncio.sleep(0.05)
        await m.stop_all()
        assert m._runners == {}
