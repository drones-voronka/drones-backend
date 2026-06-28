from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio

_MAX_GRID = 256


@dataclass
class DEM:
    """РЕЛЬЕФ ИЗ GEOTIFF"""

    heights: np.ndarray
    bounds: tuple[float, float, float, float]
    crs: str

    # Загрузка GeoTIFF
    @classmethod
    def from_geotiff(cls, path: str | Path) -> DEM:
        with rasterio.open(path) as src:
            band = src.read(1).astype(np.float64)
            if src.nodata is not None:
                band[band == src.nodata] = np.nan
            bounds = (
                float(src.bounds.left),
                float(src.bounds.bottom),
                float(src.bounds.right),
                float(src.bounds.top),
            )
            crs = src.crs.to_string() if src.crs is not None else ""
        return cls(heights=band, bounds=bounds, crs=crs)

    # Сетка высот
    def grid(self, max_size: int = _MAX_GRID) -> dict:
        heights = self._downsample(self.heights, max_size)
        finite = heights[np.isfinite(heights)]
        z_min = float(finite.min()) if finite.size else 0.0
        z_max = float(finite.max()) if finite.size else 0.0
        rows, cols = heights.shape
        west, south, east, north = self.bounds
        return {
            "heights": np.where(np.isfinite(heights), heights, None).tolist(),
            "rows": rows,
            "cols": cols,
            "bounds": {"west": west, "south": south, "east": east, "north": north},
            "z_min": z_min,
            "z_max": z_max,
        }

    # Прореживание сетки
    @staticmethod
    def _downsample(heights: np.ndarray, max_size: int) -> np.ndarray:
        rows, cols = heights.shape
        if rows <= max_size and cols <= max_size:
            return heights
        row_step = max(1, int(np.ceil(rows / max_size)))
        col_step = max(1, int(np.ceil(cols / max_size)))
        return heights[::row_step, ::col_step]


# Пример использования
# dem = DEM.from_geotiff("/data/terrain.tif")
# payload = dem.grid()
# index.build(dem.heights)


# Синтетический рельеф
def demo_heights() -> np.ndarray:
    rng = np.random.default_rng(0)
    rows, cols = 40, 160
    cc = np.arange(cols)
    return np.stack(
        [
            np.sin(cc * (0.12 + 0.01 * r))
            + 0.6 * np.sin(cc * (0.04 + 0.004 * r) + r * 0.2)
            + rng.normal(0, 0.15, cols)
            for r in range(rows)
        ]
    )


# Синтетический DEM
def demo_dem() -> DEM:
    return DEM(heights=demo_heights(), bounds=(0.0, 0.0, 1.0, 1.0), crs="EPSG:4326")
