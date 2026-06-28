from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import rasterio
from rasterio import windows
from rasterio.warp import Resampling, calculate_default_transform, reproject

_TILE_SIZES = (256, 512)
_CATEGORIES = (("flat", 10.0), ("plain", 60.0), ("hills", 200.0))


# Зона UTM
def utm_epsg_for(lon: float, lat: float) -> int:
    zone = int((lon + 180.0) / 6.0) + 1
    return (32600 if lat >= 0 else 32700) + zone


# Категория рельефа
def categorize_std(std: float) -> str:
    for name, ceiling in _CATEGORIES:
        if std < ceiling:
            return name
    return "mountain"


# Сетка окон
def plan_windows(width: int, height: int, tile: int, overlap: int = 0) -> list[tuple[int, int]]:
    step = max(1, tile - overlap)
    cols = range(0, width - tile + 1, step)
    rows = range(0, height - tile + 1, step)
    return [(col, row) for row in rows for col in cols]


class DemSlicer:
    """НАРЕЗКА РЕЛЬЕФА НА ТАЙЛЫ"""

    def __init__(
        self,
        tile_sizes: tuple[int, ...] = _TILE_SIZES,
        overlap: int = 0,
        resampling: Resampling = Resampling.bilinear,
        min_coverage: float = 0.98,
    ) -> None:
        self.tile_sizes = tile_sizes
        self.overlap = overlap
        self.resampling = resampling
        self.min_coverage = min_coverage

    # Чтение в метрах
    def _load_metric(self, src_path: Path) -> tuple[np.ndarray, object, object]:
        with rasterio.open(src_path) as src:
            if src.crs is not None and src.crs.is_projected:
                band = src.read(1).astype("float32")
                if src.nodata is not None:
                    band[band == src.nodata] = np.nan
                return band, src.transform, src.crs
            west, south, east, north = src.bounds
            dst_crs = rasterio.CRS.from_epsg(
                utm_epsg_for((west + east) / 2.0, (south + north) / 2.0)
            )
            transform, width, height = calculate_default_transform(
                src.crs, dst_crs, src.width, src.height, *src.bounds
            )
            dst = np.full((height, width), np.nan, dtype="float32")
            reproject(
                source=src.read(1),
                destination=dst,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=dst_crs,
                src_nodata=src.nodata,
                dst_nodata=np.nan,
                resampling=self.resampling,
            )
            return dst, transform, dst_crs

    # Запись тайла
    def _write_tile(
        self, out: Path, patch: np.ndarray, transform: object, crs: object
    ) -> None:
        rows, cols = patch.shape
        with rasterio.open(
            out, "w", driver="GTiff", height=rows, width=cols, count=1,
            dtype="float32", crs=crs, transform=transform, nodata=np.nan,
        ) as dst:
            dst.write(patch, 1)

    # Нарезка источника
    def run(self, src_path: str | Path, out_dir: str | Path) -> list[dict]:
        src_path, out_dir = Path(src_path), Path(out_dir)
        band, transform, crs = self._load_metric(src_path)
        height, width = band.shape
        report: list[dict] = []
        for tile in self.tile_sizes:
            target = out_dir / str(tile)
            target.mkdir(parents=True, exist_ok=True)
            for col, row in plan_windows(width, height, tile, self.overlap):
                patch = band[row : row + tile, col : col + tile]
                finite = patch[np.isfinite(patch)]
                if finite.size < self.min_coverage * patch.size:
                    continue
                std = float(finite.std())
                category = categorize_std(std)
                window = windows.Window(col, row, tile, tile)
                name = f"{src_path.stem}_{tile}_r{row}c{col}_std{std:.0f}_{category}.tif"
                self._write_tile(
                    target / name, patch, windows.transform(window, transform), crs
                )
                report.append(
                    {"file": name, "tile": tile, "std": std, "category": category}
                )
        return report


# Запуск из консоли
def main() -> None:
    parser = argparse.ArgumentParser(description="Нарезка DEM на квадратные тайлы")
    parser.add_argument("sources", nargs="+", help="Исходные GeoTIFF")
    parser.add_argument("-o", "--out", default="data/dem/tiles", help="Папка тайлов")
    parser.add_argument("--sizes", type=int, nargs="+", default=list(_TILE_SIZES))
    parser.add_argument("--overlap", type=int, default=0)
    parser.add_argument("--min-coverage", type=float, default=0.98)
    args = parser.parse_args()
    slicer = DemSlicer(
        tile_sizes=tuple(args.sizes), overlap=args.overlap, min_coverage=args.min_coverage
    )
    rows: list[dict] = []
    for source in args.sources:
        produced = slicer.run(source, args.out)
        rows.extend(produced)
        print(f"{source}: {len(produced)} тайлов")
    for row in sorted(rows, key=lambda r: r["std"], reverse=True):
        print(f"  {row['std']:7.1f}  {row['category']:8}  {row['file']}")


if __name__ == "__main__":
    main()


# Пример использования
# slicer = DemSlicer(tile_sizes=(256, 512), overlap=0)
# report = slicer.run("data/dem/raw/kavkaz.tif", "data/dem/tiles")
