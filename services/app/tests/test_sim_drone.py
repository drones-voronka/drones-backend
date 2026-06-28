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
