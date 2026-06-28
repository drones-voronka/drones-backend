import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient

from app.main import app
from app.modules.simulation import router as sim_router
from app.modules.simulation.manager import SimManager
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
