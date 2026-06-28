import numpy as np
import pytest

from app.modules.navigation.terrain import TerrainIndex


# Релокализация в top-K
@pytest.mark.asyncio
async def test_relocalize_topk(qdrant_up: None) -> None:
    rng = np.random.default_rng(42)
    rows, cols, length = 40, 160, 64
    cc = np.arange(cols)
    dem = np.zeros((rows, cols))
    for r in range(rows):
        dem[r] = (
            np.sin(cc * (0.15 + 0.01 * r))
            + 0.6 * np.sin(cc * (0.05 + 0.005 * r) + r * 0.3)
            + rng.normal(0, 0.15, cols)
        )

    idx = TerrainIndex(collection="test_terrain_topk")
    true_r, true_c = 17, 40
    try:
        count = await idx.build(dem, length=length, step=2)
        assert count > 0

        profile = dem[true_r, true_c : true_c + length] + rng.normal(0, 0.1, length) + 5.0
        hits = await idx.relocalize(profile.tolist(), k=5)

        assert any(h["lat"] == float(true_r) and h["lon"] == float(true_c) for h in hits)
    finally:
        await idx.drop("test_terrain_topk")
        await idx.close()


# Демо-индекс непуст
@pytest.mark.asyncio
async def test_build_demo_populates(qdrant_up: None) -> None:
    idx = TerrainIndex(collection="test_terrain_demo")
    try:
        count = await idx.build_demo()
        assert count > 0
    finally:
        await idx.drop("test_terrain_demo")
        await idx.close()
