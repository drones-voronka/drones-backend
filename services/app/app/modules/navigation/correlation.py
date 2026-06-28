from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


# Профиль высот
def absolute_profile(baro: Sequence[float], radar: Sequence[float]) -> np.ndarray:
    return np.asarray(baro, dtype=float) - np.asarray(radar, dtype=float)


# Билинейный сэмпл
def bilinear_sample(heights: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    max_r, max_c = heights.shape[0] - 1, heights.shape[1] - 1
    rows = np.clip(rows, 0, max_r)
    cols = np.clip(cols, 0, max_c)
    r0 = np.floor(rows).astype(int)
    c0 = np.floor(cols).astype(int)
    r1 = np.minimum(r0 + 1, max_r)
    c1 = np.minimum(c0 + 1, max_c)
    fr = rows - r0
    fc = cols - c0
    top = heights[r0, c0] * (1 - fc) + heights[r0, c1] * fc
    bot = heights[r1, c0] * (1 - fc) + heights[r1, c1] * fc
    return top * (1 - fr) + bot * fr


# Луч профиля
def ray_profile(
    heights: np.ndarray,
    anchor: tuple[float, float],
    azimuth_deg: float,
    length: int,
    step: float = 1.0,
) -> np.ndarray:
    az = math.radians(azimuth_deg)
    drow, dcol = -math.cos(az), math.sin(az)
    idx = np.arange(length) * step
    rows = anchor[0] + idx * drow
    cols = anchor[1] + idx * dcol
    return bilinear_sample(heights, rows, cols)


# Корреляция Пирсона
def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    da = math.sqrt(float((a * a).sum()))
    db = math.sqrt(float((b * b).sum()))
    if da < 1e-9 or db < 1e-9:
        return 0.0
    return float((a * b).sum() / (da * db))


@dataclass
class TrnFix:
    """ФИКС ОТ TRN-КОРРЕЛЯЦИИ"""

    row: float
    col: float
    azimuth: float
    offset: int
    confidence: float
    corr: np.ndarray


# Пример использования
# fix = TrnFix(row=128.0, col=64.5, azimuth=90.0, offset=3, confidence=0.97, corr=np.zeros((360, 64)))


class TrnSolver:
    """КОРРЕЛЯЦИЯ ПРОФИЛЯ ПО РЕЛЬЕФУ"""

    def __init__(self, heights: np.ndarray, n_offsets: int = 64, step: float = 1.0) -> None:
        self.heights = np.asarray(heights, dtype=float)
        self.n_offsets = n_offsets
        self.step = step

    # Карта корреляции
    def _corr_matrix(self, measured: np.ndarray, anchor: tuple[float, float]) -> np.ndarray:
        m = measured.size
        length = m + self.n_offsets
        corr = np.zeros((360, self.n_offsets), dtype=float)
        for az in range(360):
            ray = ray_profile(self.heights, anchor, float(az), length, self.step)
            for off in range(self.n_offsets):
                corr[az, off] = _pearson(measured, ray[off : off + m])
        return corr

    # Решение по профилю
    def solve(self, measured: np.ndarray, anchor: tuple[float, float]) -> TrnFix:
        measured = np.asarray(measured, dtype=float)
        corr = self._corr_matrix(measured, anchor)
        flat = int(corr.argmax())
        az, off = divmod(flat, self.n_offsets)
        rad = math.radians(az)
        reach = (off + measured.size - 1) * self.step
        row = anchor[0] + reach * (-math.cos(rad))
        col = anchor[1] + reach * math.sin(rad)
        confidence = max(0.0, min(1.0, float(corr[az, off])))
        return TrnFix(row=row, col=col, azimuth=float(az), offset=off,
                      confidence=confidence, corr=corr)


# Пример использования
# solver = TrnSolver(tile_heights, n_offsets=64, step=1.0)
# fix = solver.solve(measured_profile, anchor=(128.0, 128.0))
# print(fix.azimuth, fix.offset, fix.confidence)
