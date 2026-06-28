import { useEffect, useMemo, useState } from 'react';

import { MaximizeIcon, MinimizeIcon, BatteryIcon } from '@/components/icons';
import { cn } from '@/utils';
import { TerrainSwarmMap } from '@/components/TerrainSwarmMap';
import { useTileTerrain, type TilePoint } from '@/features/telemetry';
import { useStand } from '@/features/stand';
import type { ActiveMission } from '@/features/mission-demo';
import { useMissionDraft } from '../draft';
import styles from './MissionMap.module.scss';

interface MissionMapProps {
  /** Доп. панель над картой (например, тулбар шага зоны). */
  toolbar?: React.ReactNode;
  className?: string;
}

const SECTOR_BUTTONS = ['Сектор 1', 'Сектор 2', 'Сектор 3'];

/**
 * Карта планирования на локальном DEM-рельефе.
 *
 * Тот же тайл-рельеф и живые борты сектора, что и на оперативной карте.
 * Клик по рельефу добавляет путевую точку — плановый маршрут и метрики
 * черновика обновляются на лету. Сектор переключается чипами.
 */
export function MissionMap({ toolbar, className }: MissionMapProps) {
  const [fullscreen, setFullscreen] = useState(false);
  const {
    sector,
    sectorIdx,
    setSectorIdx,
    waypoints,
    setWaypoints,
    addWaypoint,
    removeLastWaypoint,
    clearWaypoints,
    setSize,
    droneId,
  } = useMissionDraft();

  const { swarm, fleet } = useStand();
  const { heights, size, zMin, zMax, loading } = useTileTerrain(sector.tile);

  // Борты выбранного сектора — живой фон планирования.
  const sectorDrones = useMemo(
    () => swarm.drones.filter((d) => d.group === sector.group),
    [swarm.drones, sector.group],
  );

  // Синхронизируем размер тайла в черновик (для метрик).
  useEffect(() => {
    if (!loading && size) setSize(size);
  }, [loading, size, setSize]);

  // Засев планового маршрута по умолчанию под размер тайла.
  useEffect(() => {
    if (loading || !size || waypoints.length) return;
    setWaypoints([
      [size * 0.72, size * 0.26],
      [size * 0.52, size * 0.46],
      [size * 0.24, size * 0.78],
    ]);
  }, [loading, size, waypoints.length, setWaypoints]);

  // Плановая «миссия» для отрисовки маршрута + меток A/B.
  const mission = useMemo<ActiveMission | null>(() => {
    if (waypoints.length < 2) return null;
    return {
      droneId: '',
      start: waypoints[0],
      goal: waypoints[waypoints.length - 1],
      route: waypoints,
      startedAt: 0,
    };
  }, [waypoints]);

  // Борт для мини-карточки: выбранный в шаге 3 либо первый в секторе.
  const cardDrone = useMemo(() => {
    const id = droneId ?? sectorDrones[0]?.id;
    return fleet.find((f) => f.id === id) ?? null;
  }, [droneId, sectorDrones, fleet]);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setFullscreen(false);
    };
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = '';
      window.removeEventListener('keydown', onKey);
    };
  }, [fullscreen]);

  const handleClick = (point: TilePoint) => addWaypoint(point);

  return (
    <div className={cn(styles.wrap, className)}>
      {toolbar}

      <div className={cn(styles.map, fullscreen && styles.fullscreen)}>
        {loading ? (
          <div className={styles.loading}>
            <span className={styles.spinner} />
            <span>Загрузка рельефа…</span>
          </div>
        ) : (
          <TerrainSwarmMap
            name={sector.tile}
            heights={heights}
            size={size}
            zMin={zMin}
            zMax={zMax}
            drones={sectorDrones}
            mission={mission}
            onTerrainClick={handleClick}
            className={styles.flightMap}
          >
            {/* ─── Переключатель сектора ─── */}
            <div className={styles.sectors}>
              {SECTOR_BUTTONS.map((label, i) => (
                <button
                  key={label}
                  type="button"
                  className={cn(
                    styles.sectorBtn,
                    i === sectorIdx && styles.sectorBtnActive,
                  )}
                  onClick={() => setSectorIdx(i)}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* ─── Развернуть / свернуть ─── */}
            <button
              type="button"
              className={styles.expand}
              aria-label={fullscreen ? 'Свернуть карту' : 'Развернуть карту'}
              onClick={() => setFullscreen((v) => !v)}
            >
              {fullscreen ? <MinimizeIcon size={16} /> : <MaximizeIcon size={16} />}
            </button>

            {/* ─── Подсказка планирования ─── */}
            <div className={styles.hint}>
              Клик по рельефу — добавить точку · {waypoints.length} тчк
              <span className={styles.hintActions}>
                <button
                  type="button"
                  className={styles.hintBtn}
                  onClick={removeLastWaypoint}
                >
                  Отменить
                </button>
                <button
                  type="button"
                  className={styles.hintBtn}
                  onClick={clearWaypoints}
                >
                  Очистить
                </button>
              </span>
            </div>

            {/* ─── Мини-карточка борта ─── */}
            {cardDrone && (
              <aside className={styles.droneCard}>
                <header className={styles.droneHead}>
                  <div>
                    <p className={styles.droneName}>{cardDrone.name}</p>
                    <p className={styles.droneId}>{cardDrone.model}</p>
                  </div>
                  <span className={styles.droneBadge}>
                    <span className={styles.droneBadgeDot} />
                    {cardDrone.src === 'TRN' ? 'TRN' : 'GNSS'}
                  </span>
                </header>
                <div className={styles.droneStats}>
                  <div className={styles.droneStat}>
                    <span className={styles.droneStatValue}>{cardDrone.altitude}</span>
                    <span className={styles.droneStatLabel}>м выс.</span>
                  </div>
                  <div className={styles.droneStat}>
                    <span className={styles.droneStatValue}>{cardDrone.speed}</span>
                    <span className={styles.droneStatLabel}>км/ч</span>
                  </div>
                  <div className={styles.droneStat}>
                    <span className={styles.droneStatValue}>
                      <BatteryIcon size={14} />
                      {cardDrone.battery}%
                    </span>
                  </div>
                </div>
              </aside>
            )}
          </TerrainSwarmMap>
        )}
      </div>
    </div>
  );
}
