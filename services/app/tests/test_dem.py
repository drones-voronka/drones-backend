import numpy as np
import pytest
import rasterio
from httpx import AsyncClient
from rasterio.transform import from_bounds

from app.modules.navigation.dem import DEM, demo_dem


# Синтетический GeoTIFF
def _write_geotiff(path, heights: np.ndarray, nodata: float | None = None) -> None:
    rows, cols = heights.shape
    transform = from_bounds(0.0, 0.0, 1.0, 1.0, cols, rows)
    profile = {
        "driver": "GTiff",
        "height": rows,
        "width": cols,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": transform,
    }
    if nodata is not None:
        profile["nodata"] = nodata
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(heights.astype("float32"), 1)


# Чтение GeoTIFF
def test_from_geotiff_reads_band(tmp_path) -> None:
    rng = np.random.default_rng(7)
    heights = rng.normal(100.0, 5.0, (30, 50)).astype("float32")
    path = tmp_path / "terrain.tif"
    _write_geotiff(path, heights)

    dem = DEM.from_geotiff(path)

    assert dem.heights.shape == (30, 50)
    assert dem.crs == "EPSG:4326"
    west, south, east, north = dem.bounds
    assert (west, south, east, north) == pytest.approx((0.0, 0.0, 1.0, 1.0))
    np.testing.assert_allclose(dem.heights, heights.astype(np.float64), rtol=1e-5)


# Обработка nodata
def test_from_geotiff_nodata_to_nan(tmp_path) -> None:
    heights = np.full((10, 10), 50.0, dtype="float32")
    heights[0, 0] = -9999.0
    path = tmp_path / "nodata.tif"
    _write_geotiff(path, heights, nodata=-9999.0)

    dem = DEM.from_geotiff(path)

    assert np.isnan(dem.heights[0, 0])
    assert np.isfinite(dem.heights[1, 1])


# Прореживание сетки
def test_grid_downsamples(tmp_path) -> None:
    heights = np.fromfunction(lambda r, c: r + c, (600, 800), dtype="float64").astype("float32")
    path = tmp_path / "big.tif"
    _write_geotiff(path, heights)

    grid = DEM.from_geotiff(path).grid(max_size=256)

    assert grid["rows"] <= 256
    assert grid["cols"] <= 256
    assert len(grid["heights"]) == grid["rows"]
    assert len(grid["heights"][0]) == grid["cols"]
    assert grid["z_min"] <= grid["z_max"]


# Min/max без даунсэмпла
def test_grid_minmax() -> None:
    dem = DEM(heights=np.array([[1.0, 5.0], [3.0, 2.0]]), bounds=(0.0, 0.0, 1.0, 1.0), crs="EPSG:4326")

    grid = dem.grid()

    assert grid["z_min"] == 1.0
    assert grid["z_max"] == 5.0
    assert grid["bounds"] == {"west": 0.0, "south": 0.0, "east": 1.0, "north": 1.0}


# Демо-DEM фронт-нейтрален
def test_demo_dem_grid() -> None:
    grid = demo_dem().grid()

    assert grid["rows"] == 40
    assert grid["cols"] == 160
    assert grid["z_min"] <= grid["z_max"]


# Эндпоинт сетки высот
@pytest.mark.asyncio
async def test_dem_endpoint(client: AsyncClient) -> None:
    response = await client.get("/navigation/dem")

    assert response.status_code == 200
    body = response.json()
    assert body["rows"] >= 1
    assert body["cols"] >= 1
    assert len(body["heights"]) == body["rows"]
    assert set(body["bounds"]) == {"west", "south", "east", "north"}
    assert body["z_min"] <= body["z_max"]
