import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  MaximizeIcon,
  MinimizeIcon,
  XIcon,
  VideoIcon,
} from '@/components/icons';
import { cn } from '@/utils';
import { TerrainSwarmMap } from '@/components/TerrainSwarmMap';
import {
  useTileTerrain,
  prefetchTileTerrain,
  type LiveDrone,
  type TilePoint,
} from '@/features/telemetry';
import {
  useMissionChoreography,
  HeatmapInset,
} from '@/features/mission-demo';
import { useStand, type FleetDrone } from '@/features/stand';
import { StreamModal } from '@/features/stream';
import styles from './OperationalMap.module.scss';

/** Сектор демо-стенда: группа роя → DEM-тайл (демо-константа). */
interface Sector {
  /** Группа борта (поле g). */
  group: string;
  /** Имя DEM-тайла на бэкенде. */
  tile: string;
  /** Подпись кнопки переключателя. */
  button: string;
  /** Человекочитаемое имя сектора. */
  label: string;
  /** Живописная цель демо-миссии в координатах тайла [row, col]. */
  demoGoal: TilePoint;
}

// ─── Соответствие сектор → тайл (захардкожено под демо) ──
const SECTORS: Sector[] = [
  {
    group: 'op-iidea-1',
    tile: 'kavkaz_256_r256c256_std372_mountain',
    button: 'Сектор 1',
    label: 'Кавказ',
    demoGoal: [40, 200],
  },
  {
    group: 'op-iidea-2',
    tile: 'mountain_dem_256_r256c512_std486_mountain',
    button: 'Сектор 2',
    label: 'mountain_dem',
    demoGoal: [60, 190],
  },
  {
    group: 'op-iidea-3',
    tile: 'altay_256_r1024c1536_std215_mountain',
    button: 'Сектор 3',
    label: 'Алтай',
    demoGoal: [220, 760],
  },
];

/** Выбирает самый наглядный борт для панели: с максимальной ошибкой. */
function pickFocusDrone(drones: LiveDrone[]): LiveDrone | null {
  if (!drones.length) return null;
  return drones.reduce((worst, d) => (d.err > worst.err ? d : worst), drones[0]);
}

/** Поля телеметрии активного борта (живые показатели стенда). */
function buildStats(drone: LiveDrone | null, info: FleetDrone | null) {
  return [
    { label: 'Заряд', value: info ? `${info.battery}%` : '—' },
    { label: 'Высота', value: info ? `${info.altitude} м` : '—' },
    { label: 'Скорость', value: info ? `${info.speed} км/ч` : '—' },
    { label: 'Навигация', value: drone ? drone.src : '—' },
    {
      label: 'Confidence',
      value: drone ? `${Math.round(drone.conf * 100)}%` : '—',
    },
    { label: 'Ошибка', value: drone ? `±${Math.round(drone.err)} м` : '—' },
  ];
}

export function OperationalMap() {
  const [fullscreen, setFullscreen] = useState(false);
  const [sectorIdx, setSectorIdx] = useState(0);
  const [streamOpen, setStreamOpen] = useState(false);

  const sector = SECTORS[sectorIdx];
  const { swarm, fleet } = useStand();
  const { drones, connected, heatmap, setFocus } = swarm;
  const { heights, size, zMin, zMax, loading } = useTileTerrain(sector.tile);
  const { mission, phase, startMission, resetMission } = useMissionChoreography({
    onFocus: setFocus,
  });

  // Борты выбранного сектора (по группе g).
  const sectorDrones = useMemo(
    () => drones.filter((d) => d.group === sector.group),
    [drones, sector.group],
  );

  const focusDrone = useMemo(() => pickFocusDrone(sectorDrones), [sectorDrones]);
  const focusInfo = useMemo(
    () => fleet.find((f) => f.id === focusDrone?.id) ?? null,
    [fleet, focusDrone],
  );
  const stats = useMemo(
    () => buildStats(focusDrone, focusInfo),
    [focusDrone, focusInfo],
  );

  // Запуск демо-миссии: фокус-борт → живописная цель сектора.
  const runDemoMission = useCallback(() => {
    if (focusDrone) startMission(focusDrone, sector.demoGoal);
  }, [focusDrone, startMission, sector.demoGoal]);

  // Клик по рельефу: произвольная цель для фокус-борта.
  const handleTerrainClick = useCallback(
    (point: TilePoint) => {
      if (focusDrone) startMission(focusDrone, point);
    },
    [focusDrone, startMission],
  );

  // Смена сектора снимает активную миссию (борт другой группы).
  useEffect(() => {
    resetMission();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sectorIdx]);

  const droneName = focusInfo?.name ?? focusDrone?.id ?? 'Нет бортов';
  const droneSub = `Сектор: ${sector.label}`;
  const droneEta = focusInfo
    ? focusInfo.status === 'in-mission' || focusInfo.status === 'warning'
      ? `ETA ${Math.max(1, Math.round((100 - focusInfo.progress) / 6))} мин`
      : 'дежурство'
    : '';

  // Предзагрузка всех тайлов — переключение секторов мгновенное.
  useEffect(() => {
    SECTORS.forEach((s) => prefetchTileTerrain(s.tile));
  }, []);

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

  return (
    <>
    <div className={cn(styles.map, fullscreen && styles.fullscreen)}>
      {loading ? (
        // Рельеф ещё грузится — нейтральная заглушка вместо белой карты.
        <div className={styles.loading}>
          <span className={styles.spinner} />
          <span className={styles.loadingText}>Загрузка рельефа…</span>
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
          onTerrainClick={handleTerrainClick}
          className={styles.flightMap}
        >
          {/* ─── Хитмапа TRN фокус-борта ─── */}
          <HeatmapInset heatmap={heatmap} />

          {/* ─── Управление демо-миссией ─── */}
          <div className={styles.mission}>
            <button
              type="button"
              className={styles.missionBtn}
              onClick={runDemoMission}
              disabled={!focusDrone || phase === 'planning'}
            >
              ▶ Демо-миссия
            </button>
            {mission && (
              <button
                type="button"
                className={styles.missionReset}
                onClick={resetMission}
              >
                Сброс
              </button>
            )}
            {phase === 'planning' && (
              <span className={styles.missionBadge}>
                Расчёт оптимального пути…
              </span>
            )}
          </div>

          {/* ─── Переключатель сектора ─── */}
          <div className={styles.sectors}>
            {SECTORS.map((s, i) => (
              <button
                key={s.group}
                type="button"
                className={cn(
                  styles.sectorBtn,
                  i === sectorIdx && styles.sectorBtnActive,
                )}
                onClick={() => setSectorIdx(i)}
              >
                {s.button}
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

          {/* ─── Телеметрия активного борта ─── */}
          <aside className={styles.telemetry}>
            <header className={styles.telemetryHead}>
              <div>
                <p className={styles.telemetryTitle}>{droneName}</p>
                <p className={styles.telemetrySub}>{droneSub}</p>
              </div>
              <button type="button" className={styles.close} aria-label="Закрыть">
                <XIcon size={16} />
              </button>
            </header>

            <div className={styles.telemetryBadges}>
              {/* Индикатор живого соединения с роем. */}
              <span className={styles.badgeState}>
                <span className={styles.badgeDot} />
                {connected ? 'online' : 'offline'}
              </span>
              <span className={styles.badgeEta}>{droneEta}</span>
            </div>

            <div className={styles.telemetryGridWrap}>
              <div className={styles.telemetryGrid}>
                {stats.map((s) => (
                  <div key={s.label} className={styles.stat}>
                    <span className={styles.statLabel}>{s.label}</span>
                    <span className={styles.statValue}>{s.value}</span>
                  </div>
                ))}
              </div>
            </div>

            <footer className={styles.telemetryFoot}>
              <button type="button" className={styles.openMission}>
                Открыть миссию
              </button>
              <button
                type="button"
                className={styles.stream}
                onClick={() => setStreamOpen(true)}
              >
                <VideoIcon size={16} />
                Эфир
              </button>
            </footer>
          </aside>
        </TerrainSwarmMap>
      )}
    </div>

    {streamOpen && (
      <StreamModal
        droneName={droneName}
        subtitle={sector.label}
        onClose={() => setStreamOpen(false)}
      />
    )}
    </>
  );
}
