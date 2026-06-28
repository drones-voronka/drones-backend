import { useEffect, useState } from 'react';

/** Сетка высот тайла: rows×cols, метры; null = nodata (NaN). */
export type HeightGrid = (number | null)[][];

/** Загруженный рельеф тайла (нормализованный для карты). */
export interface TileTerrain {
  name: string;
  heights: HeightGrid;
  /** Размер стороны сетки (rows = cols в демо-тайлах). */
  size: number;
  zMin: number;
  zMax: number;
}

/** Результат хука загрузки рельефа. */
export interface TileTerrainState {
  heights: HeightGrid;
  size: number;
  zMin: number;
  zMax: number;
  loading: boolean;
}

/** Ответ эндпоинта /simulation/tiles/{name}/heights. */
interface TileHeightsResponse {
  name: string;
  rows: number;
  cols: number;
  src_rows: number;
  src_cols: number;
  z_min: number;
  z_max: number;
  heights: HeightGrid;
}

// Модульный кэш по имени тайла, чтобы не грузить рельеф повторно.
const cache = new Map<string, TileTerrain>();
// Параллельные запросы по одному имени делят общий промис.
const inflight = new Map<string, Promise<TileTerrain>>();

/** Базовый адрес API без хвостового слэша. */
function apiBase(): string {
  const base = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  return base.replace(/\/+$/, '');
}

/** Загрузка и нормализация рельефа тайла. */
async function fetchTerrain(name: string): Promise<TileTerrain> {
  const res = await fetch(`${apiBase()}/simulation/tiles/${name}/heights`);
  if (!res.ok) {
    throw new Error(`Не удалось загрузить рельеф тайла ${name}: ${res.status}`);
  }
  const data = (await res.json()) as TileHeightsResponse;
  const heights = data.heights ?? [];
  const size = data.rows || heights.length || 256;
  return {
    name: data.name ?? name,
    heights,
    size,
    zMin: data.z_min,
    zMax: data.z_max,
  };
}

/** Запрос рельефа с защитой от дублей. */
function loadTerrain(name: string): Promise<TileTerrain> {
  const cached = cache.get(name);
  if (cached) return Promise.resolve(cached);

  const pending = inflight.get(name);
  if (pending) return pending;

  const promise = fetchTerrain(name)
    .then((terrain) => {
      cache.set(name, terrain);
      inflight.delete(name);
      return terrain;
    })
    .catch((err: unknown) => {
      inflight.delete(name);
      throw err;
    });

  inflight.set(name, promise);
  return promise;
}

/** Предзагрузка рельефа в фоне (например, всех секторов сразу). */
export function prefetchTileTerrain(name: string): void {
  if (cache.has(name)) return;
  loadTerrain(name).catch(() => {
    // Фоновую предзагрузку молча игнорируем — основной хук покажет ошибку/спиннер.
  });
}

/**
 * Загрузка локального рельефа DEM-тайла по имени.
 *
 * Кэширует результат по name в модульном Map, поэтому повторное обращение к
 * тому же тайлу мгновенно. Пока идёт загрузка — loading=true и пустая сетка.
 *
 * @example
 *   const { heights, size, zMin, zMax, loading } = useTileTerrain(tileName);
 */
export function useTileTerrain(name: string): TileTerrainState {
  const [terrain, setTerrain] = useState<TileTerrain | null>(
    () => cache.get(name) ?? null,
  );
  const [loading, setLoading] = useState<boolean>(() => !cache.has(name));

  useEffect(() => {
    const cached = cache.get(name);
    if (cached) {
      setTerrain(cached);
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);

    loadTerrain(name)
      .then((loaded) => {
        if (cancelled) return;
        setTerrain(loaded);
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [name]);

  return {
    heights: terrain?.heights ?? [],
    size: terrain?.size ?? 256,
    zMin: terrain?.zMin ?? 0,
    zMax: terrain?.zMax ?? 1,
    loading,
  };
}
