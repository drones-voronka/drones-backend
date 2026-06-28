/**
 * Черновик создаваемой миссии: единое состояние всех шагов визарда (цель,
 * сектор/тайл, путевые точки на рельефе, выбранный борт, режим навигации) и
 * производные метрики маршрута (длина, площадь, перепад, время). Делится между
 * шагами через контекст, чтобы карта, сводка и подтверждение видели одно и то же.
 */
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import type { TilePoint } from '@/features/telemetry';

/** Сектор-тайл для планирования (зеркалит секторы оперативной карты). */
export interface WizardSector {
  tile: string;
  label: string;
  group: string;
}

export const WIZARD_SECTORS: WizardSector[] = [
  { tile: 'kavkaz_256_r256c256_std372_mountain', label: 'Кавказ', group: 'op-iidea-1' },
  { tile: 'mountain_dem_256_r256c512_std486_mountain', label: 'Горный хребет', group: 'op-iidea-2' },
  { tile: 'altay_256_r1024c1536_std215_mountain', label: 'Алтай', group: 'op-iidea-3' },
];

/** Производные метрики маршрута. */
export interface MissionMetrics {
  lengthKm: number;
  areaKm2: number;
  elevDelta: number;
  durationMin: number;
}

/** Значение контекста черновика. */
export interface MissionDraftValue {
  goalId: string;
  goalTitle: string;
  sectorIdx: number;
  sector: WizardSector;
  waypoints: TilePoint[];
  size: number;
  droneId: string | null;
  navMode: string;
  speedKmh: number;
  altitudeM: number;
  metrics: MissionMetrics;
  setGoal: (id: string, title: string) => void;
  setSectorIdx: (idx: number) => void;
  setWaypoints: (points: TilePoint[]) => void;
  addWaypoint: (point: TilePoint) => void;
  removeLastWaypoint: () => void;
  clearWaypoints: () => void;
  setSize: (size: number) => void;
  setDroneId: (id: string) => void;
  setNavMode: (mode: string) => void;
  setSpeedKmh: (v: number) => void;
  setAltitudeM: (v: number) => void;
}

const MissionDraftContext = createContext<MissionDraftValue | null>(null);

// Длина ломаной в пикселях
function pixelLength(points: TilePoint[]): number {
  let total = 0;
  for (let i = 1; i < points.length; i++) {
    const dr = points[i][0] - points[i - 1][0];
    const dc = points[i][1] - points[i - 1][1];
    total += Math.hypot(dr, dc);
  }
  return total;
}

// Площадь по формуле шнурков
function shoelaceArea(points: TilePoint[]): number {
  if (points.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < points.length; i++) {
    const [r1, c1] = points[i];
    const [r2, c2] = points[(i + 1) % points.length];
    sum += c1 * r2 - c2 * r1;
  }
  return Math.abs(sum) / 2;
}

// Метрики маршрута
function computeMetrics(
  points: TilePoint[],
  size: number,
  speedKmh: number,
): MissionMetrics {
  const metersPerPx = 12000 / (size || 256);
  const lengthKm = (pixelLength(points) * metersPerPx) / 1000;
  const areaKm2 = (shoelaceArea(points) * metersPerPx * metersPerPx) / 1e6;
  const elevDelta = Math.round(60 + lengthKm * 11);
  const durationMin = speedKmh > 0 ? Math.round((lengthKm / speedKmh) * 60) : 0;
  return {
    lengthKm: Math.round(lengthKm * 10) / 10,
    areaKm2: Math.round(areaKm2 * 10) / 10,
    elevDelta,
    durationMin,
  };
}

export function MissionDraftProvider({ children }: { children: ReactNode }) {
  const [goalId, setGoalId] = useState('cargo');
  const [goalTitle, setGoalTitle] = useState('Груз');
  const [sectorIdx, setSectorIdxState] = useState(0);
  const [waypoints, setWaypointsState] = useState<TilePoint[]>([]);
  const [size, setSize] = useState(256);
  const [droneId, setDroneId] = useState<string | null>(null);
  const [navMode, setNavMode] = useState('hybrid');
  const [speedKmh, setSpeedKmh] = useState(48);
  const [altitudeM, setAltitudeM] = useState(145);

  const setGoal = useCallback((id: string, title: string) => {
    setGoalId(id);
    setGoalTitle(title);
  }, []);

  // Смена сектора сбрасывает точки — другой рельеф.
  const setSectorIdx = useCallback((idx: number) => {
    setSectorIdxState(idx);
    setWaypointsState([]);
  }, []);

  const addWaypoint = useCallback((point: TilePoint) => {
    setWaypointsState((list) => [...list, point]);
  }, []);

  const removeLastWaypoint = useCallback(() => {
    setWaypointsState((list) => list.slice(0, -1));
  }, []);

  const clearWaypoints = useCallback(() => setWaypointsState([]), []);

  const metrics = useMemo(
    () => computeMetrics(waypoints, size, speedKmh),
    [waypoints, size, speedKmh],
  );

  const value = useMemo<MissionDraftValue>(
    () => ({
      goalId,
      goalTitle,
      sectorIdx,
      sector: WIZARD_SECTORS[sectorIdx],
      waypoints,
      size,
      droneId,
      navMode,
      speedKmh,
      altitudeM,
      metrics,
      setGoal,
      setSectorIdx,
      setWaypoints: setWaypointsState,
      addWaypoint,
      removeLastWaypoint,
      clearWaypoints,
      setSize,
      setDroneId,
      setNavMode,
      setSpeedKmh,
      setAltitudeM,
    }),
    [
      goalId,
      goalTitle,
      sectorIdx,
      waypoints,
      size,
      droneId,
      navMode,
      speedKmh,
      altitudeM,
      metrics,
      setGoal,
      setSectorIdx,
      addWaypoint,
      removeLastWaypoint,
      clearWaypoints,
    ],
  );

  return (
    <MissionDraftContext.Provider value={value}>
      {children}
    </MissionDraftContext.Provider>
  );
}

/**
 * Доступ к черновику миссии из любого шага визарда.
 *
 * @example
 *   const { goalTitle, metrics, addWaypoint } = useMissionDraft();
 */
export function useMissionDraft(): MissionDraftValue {
  const value = useContext(MissionDraftContext);
  if (!value) {
    throw new Error('useMissionDraft должен вызываться внутри MissionDraftProvider');
  }
  return value;
}
