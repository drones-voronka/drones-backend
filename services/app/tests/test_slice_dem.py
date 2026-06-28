import numpy as np
import rasterio

from scripts.slice_dem import (
    DemSlicer,
    categorize_std,
    plan_windows,
    utm_epsg_for,
)


class TestUtmEpsg:
    def test_kavkaz_zone(self):
        assert utm_epsg_for(42.7, 43.2) == 32638

    def test_altay_zone(self):
        assert utm_epsg_for(86.6, 49.8) == 32645

    def test_southern_hemisphere(self):
        assert utm_epsg_for(20.0, -33.9) == 32734

    def test_zone_boundary(self):
        assert utm_epsg_for(0.0, 10.0) == 32631


class TestCategorize:
    def test_flat(self):
        assert categorize_std(5.0) == "flat"

    def test_plain(self):
        assert categorize_std(30.0) == "plain"

    def test_hills(self):
        assert categorize_std(188.0) == "hills"

    def test_mountain(self):
        assert categorize_std(628.0) == "mountain"

    def test_boundaries(self):
        assert categorize_std(10.0) == "plain"
        assert categorize_std(60.0) == "hills"
        assert categorize_std(200.0) == "mountain"


class TestPlanWindows:
    def test_exact_grid(self):
        assert len(plan_windows(512, 512, 256)) == 4

    def test_only_full_tiles(self):
        wins = plan_windows(600, 300, 256)
        assert len(wins) == 2
        for col, row in wins:
            assert col + 256 <= 600
            assert row + 256 <= 300

    def test_overlap(self):
        assert len(plan_windows(512, 512, 256, overlap=128)) == 9

    def test_too_small(self):
        assert plan_windows(100, 100, 256) == []


class TestDemSlicer:
    def _write_dem(self, path, crs="EPSG:4326"):
        rng = np.random.default_rng(0)
        rows, cols = 300, 300
        heights = (rng.normal(0, 50, (rows, cols)) + np.linspace(0, 500, cols)).astype("float32")
        transform = rasterio.transform.from_bounds(42.0, 43.0, 42.3, 43.3, cols, rows)
        with rasterio.open(
            path, "w", driver="GTiff", height=rows, width=cols, count=1,
            dtype="float32", crs=crs, transform=transform, nodata=None,
        ) as dst:
            dst.write(heights, 1)

    def _write_void_dem(self, path):
        rng = np.random.default_rng(0)
        rows, cols = 300, 300
        heights = (rng.normal(0, 50, (rows, cols)) + np.linspace(0, 500, cols)).astype("float32")
        heights[:, :70] = np.nan
        transform = rasterio.transform.from_origin(500000.0, 4800000.0, 30.0, 30.0)
        with rasterio.open(
            path, "w", driver="GTiff", height=rows, width=cols, count=1,
            dtype="float32", crs="EPSG:32638", transform=transform, nodata=np.nan,
        ) as dst:
            dst.write(heights, 1)

    def test_slices_and_categorizes(self, tmp_path):
        src = tmp_path / "src.tif"
        out = tmp_path / "tiles"
        self._write_dem(src)
        report = DemSlicer(tile_sizes=(256,), min_coverage=0.9).run(src, out)
        assert report, "ожидались нарезанные тайлы"
        produced = list(out.rglob("*.tif"))
        assert produced
        for tile in produced:
            with rasterio.open(tile) as t:
                assert t.width == 256 and t.height == 256
                assert t.crs.is_projected
        names = " ".join(p.name for p in produced)
        assert any(cat in names for cat in ("flat", "plain", "hills", "mountain"))

    def test_skips_partial_coverage_tiles(self, tmp_path):
        src = tmp_path / "void.tif"
        out = tmp_path / "tiles"
        self._write_void_dem(src)
        report = DemSlicer(tile_sizes=(256,)).run(src, out)
        assert report == [], "тайл с NaN-каймой должен быть отброшен по покрытию"
        for tile in out.rglob("*.tif"):
            with rasterio.open(tile) as t:
                assert np.isfinite(t.read(1)).all()
