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
