from collections.abc import Sequence

import numpy as np
from qdrant_client import AsyncQdrantClient, models

from app.core.config import settings
from app.modules.navigation.dem import demo_heights

_COLLECTION = "terrain_fingerprints"
_PROFILE_LEN = 64


class TerrainIndex:
    """ИНДЕКС ОТПЕЧАТКОВ РЕЛЬЕФА"""

    def __init__(self, collection: str = _COLLECTION) -> None:
        self.collection = collection
        self._client: AsyncQdrantClient | None = None

    # Клиент
    def _qdrant(self) -> AsyncQdrantClient:
        if self._client is None:
            self._client = AsyncQdrantClient(url=settings.qdrant_url)
        return self._client

    # Нормировка профиля
    @staticmethod
    def _fingerprint(profile: Sequence[float]) -> list[float]:
        arr = np.asarray(profile, dtype=float)
        std = float(arr.std())
        if std < 1e-9:
            return [0.0] * arr.size
        return ((arr - arr.mean()) / std).tolist()

    # Индексация DEM
    async def build(self, dem: np.ndarray, length: int = _PROFILE_LEN, step: int = 1) -> int:
        await self.drop(self.collection)
        await self._qdrant().create_collection(
            collection_name=self.collection,
            vectors_config=models.VectorParams(size=length, distance=models.Distance.COSINE),
        )
        rows, cols = dem.shape
        points: list[models.PointStruct] = []
        for row in range(rows):
            for col in range(0, cols - length + 1, step):
                points.append(
                    models.PointStruct(
                        id=len(points),
                        vector=self._fingerprint(dem[row, col : col + length]),
                        payload={"lat": float(row), "lon": float(col)},
                    )
                )
        await self._qdrant().upsert(collection_name=self.collection, points=points)
        return len(points)

    # Релокализация
    async def relocalize(self, profile: Sequence[float], k: int = 5) -> list[dict]:
        response = await self._qdrant().query_points(
            collection_name=self.collection,
            query=self._fingerprint(profile),
            limit=k,
        )
        return [
            {"lat": p.payload["lat"], "lon": p.payload["lon"], "score": p.score}
            for p in response.points
        ]

    # Демо-индекс рельефа
    async def build_demo(self, length: int = _PROFILE_LEN) -> int:
        return await self.build(demo_heights(), length=length, step=2)

    # Удаление коллекции
    async def drop(self, collection: str) -> None:
        if await self._qdrant().collection_exists(collection):
            await self._qdrant().delete_collection(collection)

    # Закрытие
    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None


# Пример использования
terrain_index = TerrainIndex()
