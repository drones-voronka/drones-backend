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

    def test_swarm_ws_ignores_non_dict_message(self, tmp_path):
        client = _client(tmp_path)
        client.post("/simulation/swarm", json=_body())
        with client.websocket_connect("/simulation/swarm/ws") as ws:
            ws.send_json(42)
            frame = ws.receive_json()
            assert frame["type"] == "swarm"
