from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

from app.modules.navigation.correlation import bilinear_sample


class TileScene:
    """СЦЕНА ПОЛЁТА ИЗ ТАЙЛА"""

    def __init__(self, name: str, heights: np.ndarray, transform: Affine, crs: str, res_m: float) -> None:
        self.name = name
        self.heights = np.asarray(heights, dtype=float)
        self.transform = transform
        self.crs = crs
        self.res_m = res_m

    # Загрузка тайла
    @classmethod
    def load(cls, path: str | Path, name: str | None = None) -> TileScene:
        path = Path(path)
        with rasterio.open(path) as src:
            band = src.read(1).astype("float64")
            if src.nodata is not None:
                band[band == src.nodata] = np.nan
            res_m = abs(src.transform.a)
            crs = src.crs.to_string() if src.crs is not None else ""
            transform = src.transform
        return cls(name or path.stem, band, transform, crs, res_m)

    # Высота в точке
    def height(self, row: float, col: float) -> float:
        return float(bilinear_sample(self.heights, np.array([row]), np.array([col]))[0])

    # Центр тайла
    @property
    def center(self) -> tuple[float, float]:
        rows, cols = self.heights.shape
        return (rows / 2.0, cols / 2.0)

    # Размер сетки
    @property
    def shape(self) -> tuple[int, int]:
        return self.heights.shape


# Пример использования
# scene = TileScene.load("data/dem/tiles/256/kavkaz_256_r0c0_std420_mountain.tif")
# h = scene.height(128.0, 64.0)
# anchor = scene.center
