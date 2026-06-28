import { Fragment, useEffect, useMemo, useRef } from 'react';
import {
  MapContainer,
  ImageOverlay,
  Polyline,
  Marker,
  Tooltip,
  useMap,
  useMapEvents,
} from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import './swarmLayers.css';

import { cn } from '@/utils';
import type { LiveDrone, TilePoint } from '@/features/telemetry';
import type { ActiveMission } from '@/features/mission-demo';
import styles from './TerrainSwarmMap.module.scss';

// ─── Цвета следов ────────────────────────────────────────
const COLOR_EST = '#f15c63'; // оценка алгоритма (est)
const COLOR_TRUTH = '#2fc98b'; // эталон (truth)
const COLOR_PLAN = '#cfe3ff'; // оставшийся плановый A*-маршрут
const COLOR_PASSED = '#6b7682'; // пройденный сегмент маршрута

// Длительность интерполяции позиции между кадрами роя (~1 Гц).
const FRAME_MS = 1000;

/** SVG квадрокоптера (вид сверху): тело, 4 луча, роторы, нос-указатель. */
const DRONE_SVG =
  '<svg viewBox="0 0 24 24" width="24" height="24" xmlns="http://www.w3.org/2000/svg">' +
  '<g stroke="currentColor" stroke-width="1.5" stroke-linecap="round">' +
  '<line x1="12" y1="12" x2="5.5" y2="5.5"/>' +
  '<line x1="12" y1="12" x2="18.5" y2="5.5"/>' +
  '<line x1="12" y1="12" x2="5.5" y2="18.5"/>' +
  '<line x1="12" y1="12" x2="18.5" y2="18.5"/>' +
  '</g>' +
  '<g fill="currentColor" stroke="currentColor" stroke-width="1">' +
  '<circle cx="5.5" cy="5.5" r="3" fill-opacity="0.3"/>' +
  '<circle cx="18.5" cy="5.5" r="3" fill-opacity="0.3"/>' +
  '<circle cx="5.5" cy="18.5" r="3" fill-opacity="0.3"/>' +
  '<circle cx="18.5" cy="18.5" r="3" fill-opacity="0.3"/>' +
  '</g>' +
  '<rect x="9" y="9" width="6" height="6" rx="1.5" fill="currentColor"/>' +
  '<path d="M12 8 L9.8 11 L14.2 11 Z" fill="#0d1014" fill-opacity="0.7"/>' +
  '</svg>';

/** Иконка старта «A». */
const START_ICON = L.divIcon({
  html: '<div class="swarm-ab swarm-ab--start">A</div>',
  className: 'swarm-icon',
  iconSize: [22, 22],
  iconAnchor: [11, 11],
});

/** Иконка цели «B». */
const GOAL_ICON = L.divIcon({
  html: '<div class="swarm-ab swarm-ab--goal">B</div>',
  className: 'swarm-icon',
  iconSize: [22, 22],
  iconAnchor: [11, 11],
});

/** Топографическая рампа: низ — тёмно-сине-зелёный … верх — светлый бежевый. */
const RAMP: { t: number; rgb: [number, number, number] }[] = [
  { t: 0.0, rgb: [24, 54, 58] },
  { t: 0.25, rgb: [46, 92, 66] },
  { t: 0.5, rgb: [110, 102, 58] },
  { t: 0.7, rgb: [142, 116, 80] },
  { t: 0.85, rgb: [196, 178, 146] },
  { t: 1.0, rgb: [240, 236, 224] },
];

/** Нейтральный тёмный пиксель для nodata/NaN. */
const NODATA_RGB: [number, number, number] = [18, 21, 26];

interface TerrainSwarmMapProps {
  /** Имя тайла — ключ мемоизации фонового рендера. */
  name: string;
  /** Сетка высот rows×cols (null = nodata). */
  heights: (number | null)[][];
  /** Размер стороны тайла в пикселях (например, 256). */
  size: number;
  zMin: number;
  zMax: number;
  /** Борты выбранного сектора (уже отфильтрованы по группе). */
  drones: LiveDrone[];
  /** Активная демо-миссия фокус-борта (старт/цель/маршрут). */
  mission?: ActiveMission | null;
  /** Клик по рельефу → точка [row, col] тайла. */
  onTerrainClick?: (point: TilePoint) => void;
  className?: string;
  /** Оверлеи поверх карты (телеметрия, кнопки). */
  children?: React.ReactNode;
}

/** Курс борта из двух последних точек следа est (0°=север/вверх). */
function computeHeading(trail: TilePoint[]): number {
  for (let i = trail.length - 1; i > 0; i--) {
    const [r2, c2] = trail[i];
    const [r1, c1] = trail[i - 1];
    const dx = c2 - c1;
    const dy = -(r2 - r1);
    if (dx !== 0 || dy !== 0) {
      return (Math.atan2(dx, dy) * 180) / Math.PI;
    }
  }
  return 0;
}

/** Иконка борта: SVG-коптер с поворотом по курсу; TRN — с пульс-кольцом. */
function buildDroneIcon(isTrn: boolean, heading: number): L.DivIcon {
  const cls = isTrn ? 'swarm-drone--trn' : 'swarm-drone--gnss';
  const pulse = isTrn ? '<span class="swarm-drone__pulse"></span>' : '';
  const html =
    `<div class="swarm-drone ${cls}">${pulse}` +
    `<span class="swarm-drone__body" style="transform:rotate(${Math.round(
      heading,
    )}deg)">${DRONE_SVG}</span>` +
    '</div>';
  return L.divIcon({
    html,
    className: 'swarm-icon',
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

/** Текст подписи борта: id, для TRN — с ошибкой в метрах. */
function buildLabel(drone: LiveDrone, isTrn: boolean): string {
  return isTrn
    ? `${drone.id} · ${Math.round(drone.err)} м`
    : `${drone.id} · GNSS`;
}

/** Класс подписи борта по статусу навигации. */
function labelClass(isTrn: boolean): string {
  return `swarm-label ${isTrn ? 'swarm-label--trn' : 'swarm-label--gnss'}`;
}

/** Поворот тела иконки на существующем элементе (без пересоздания divIcon). */
function applyHeading(marker: L.Marker, heading: number): void {
  const el = marker.getElement();
  const body = el?.querySelector('.swarm-drone__body') as HTMLElement | null;
  if (body) body.style.transform = `rotate(${Math.round(heading)}deg)`;
}

/** Индекс ближайшей точки маршрута к позиции борта [row, col]. */
function nearestRouteIndex(route: TilePoint[], point: TilePoint): number {
  let best = 0;
  let bestDist = Infinity;
  for (let i = 0; i < route.length; i++) {
    const dr = route[i][0] - point[0];
    const dc = route[i][1] - point[1];
    const dist = dr * dr + dc * dc;
    if (dist < bestDist) {
      bestDist = dist;
      best = i;
    }
  }
  return best;
}

/** Накопленное состояние интерполяции одного борта. */
interface DroneMarkerEntry {
  marker: L.Marker;
  fromLat: number;
  fromLng: number;
  toLat: number;
  toLng: number;
  start: number;
  isTrn: boolean;
  animating: boolean;
}

/**
 * Императивный слой иконок роя с плавной интерполяцией ~60fps.
 *
 * React-кадры приходят ~1 Гц и только переназначают цель интерполяции; саму
 * позицию двигает rAF-петля через marker.setLatLng (вне реактивного цикла).
 * divIcon пересоздаётся лишь при смене GNSS↔TRN; курс обновляется на
 * существующем элементе. Подписи — permanent-tooltip, едут вместе с маркером.
 */
function SwarmDroneLayer({
  drones,
  size,
}: {
  drones: LiveDrone[];
  size: number;
}) {
  const map = useMap();
  const entriesRef = useRef<Map<string, DroneMarkerEntry>>(new Map());

  // Применение свежего кадра: цели интерполяции, иконки, подписи.
  useEffect(() => {
    const entries = entriesRef.current;
    const seen = new Set<string>();

    for (const d of drones) {
      seen.add(d.id);
      const isTrn = d.src === 'TRN';
      const heading = computeHeading(d.estTrail);
      const toLat = size - d.row;
      const toLng = d.col;
      const label = buildLabel(d, isTrn);

      const entry = entries.get(d.id);
      if (!entry) {
        const marker = L.marker([toLat, toLng], {
          icon: buildDroneIcon(isTrn, heading),
          keyboard: false,
        });
        marker.bindTooltip(label, {
          permanent: true,
          direction: 'right',
          offset: [10, 0],
          className: labelClass(isTrn),
        });
        marker.addTo(map);
        entries.set(d.id, {
          marker,
          fromLat: toLat,
          fromLng: toLng,
          toLat,
          toLng,
          start: performance.now(),
          isTrn,
          animating: false,
        });
        continue;
      }

      // Текущая отрисованная позиция — начало новой интерполяции.
      const cur = entry.marker.getLatLng();
      entry.fromLat = cur.lat;
      entry.fromLng = cur.lng;
      entry.toLat = toLat;
      entry.toLng = toLng;
      entry.start = performance.now();
      entry.animating = true;

      // Пересоздаём divIcon только при смене статуса навигации.
      if (entry.isTrn !== isTrn) {
        entry.marker.setIcon(buildDroneIcon(isTrn, heading));
        const tipEl = entry.marker.getTooltip()?.getElement();
        if (tipEl) {
          tipEl.classList.toggle('swarm-label--trn', isTrn);
          tipEl.classList.toggle('swarm-label--gnss', !isTrn);
        }
        entry.isTrn = isTrn;
      }

      applyHeading(entry.marker, heading);
      entry.marker.setTooltipContent(label);
    }

    // Убираем борты, пропавшие из кадра/сектора.
    for (const [id, entry] of entries) {
      if (!seen.has(id)) {
        entry.marker.remove();
        entries.delete(id);
      }
    }
  }, [drones, map, size]);

  // rAF-петля: плавно двигает маркеры между кадрами; чисто гасится при размонтировании.
  useEffect(() => {
    let raf = 0;
    const tick = (now: number) => {
      for (const entry of entriesRef.current.values()) {
        if (!entry.animating) continue;
        const t = (now - entry.start) / FRAME_MS;
        if (t >= 1) {
          entry.marker.setLatLng([entry.toLat, entry.toLng]);
          entry.animating = false;
          continue;
        }
        entry.marker.setLatLng([
          entry.fromLat + (entry.toLat - entry.fromLat) * t,
          entry.fromLng + (entry.toLng - entry.fromLng) * t,
        ]);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    const entries = entriesRef.current;
    return () => {
      cancelAnimationFrame(raf);
      for (const entry of entries.values()) entry.marker.remove();
      entries.clear();
    };
  }, []);

  return null;
}

/** Цвет точки рампы по нормированной высоте t∈[0,1]. */
function rampColor(t: number): [number, number, number] {
  const x = Math.min(1, Math.max(0, t));
  for (let i = 1; i < RAMP.length; i++) {
    if (x <= RAMP[i].t) {
      const a = RAMP[i - 1];
      const b = RAMP[i];
      const k = (x - a.t) / (b.t - a.t || 1);
      return [
        Math.round(a.rgb[0] + (b.rgb[0] - a.rgb[0]) * k),
        Math.round(a.rgb[1] + (b.rgb[1] - a.rgb[1]) * k),
        Math.round(a.rgb[2] + (b.rgb[2] - a.rgb[2]) * k),
      ];
    }
  }
  return RAMP[RAMP.length - 1].rgb;
}

/** Рендер высот в canvas с топо-рампой и хилшейдом → dataURL. */
function renderTerrain(
  heights: (number | null)[][],
  zMin: number,
  zMax: number,
): string {
  const rows = heights.length;
  const cols = rows ? heights[0].length : 0;
  if (!rows || !cols) return '';

  const canvas = document.createElement('canvas');
  canvas.width = cols;
  canvas.height = rows;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';

  const img = ctx.createImageData(cols, rows);
  const span = zMax - zMin || 1;
  // Масштаб градиента: приводит перепад высот к величине ~1 на пиксель.
  const zScale = rows / span;

  // Высота с зажимом индексов; null/NaN → null.
  const at = (r: number, c: number): number | null => {
    const rr = Math.min(rows - 1, Math.max(0, r));
    const cc = Math.min(cols - 1, Math.max(0, c));
    const v = heights[rr][cc];
    return v == null || Number.isNaN(v) ? null : v;
  };

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const h = at(r, c);
      const idx = (r * cols + c) * 4;

      if (h == null) {
        img.data[idx] = NODATA_RGB[0];
        img.data[idx + 1] = NODATA_RGB[1];
        img.data[idx + 2] = NODATA_RGB[2];
        img.data[idx + 3] = 255;
        continue;
      }

      const [cr, cg, cb] = rampColor((h - zMin) / span);

      // Градиент высот по col (dx) и row (dy); пропуски заменяем центром.
      const dx = ((at(r, c + 1) ?? h) - (at(r, c - 1) ?? h)) * 0.5 * zScale;
      const dy = ((at(r + 1, c) ?? h) - (at(r - 1, c) ?? h)) * 0.5 * zScale;

      // Освещение сверху-слева: нормаль (-dx,-dy,1) · свет (-1,-1,1.5).
      const nx = -dx;
      const ny = -dy;
      const nz = 1;
      const nLen = Math.hypot(nx, ny, nz) || 1;
      const lx = -1;
      const ly = -1;
      const lz = 1.5;
      const lLen = Math.hypot(lx, ly, lz);
      const illum = (nx * lx + ny * ly + nz * lz) / (nLen * lLen);
      // Яркость 0.7..1.3 от освещённости.
      const factor = 0.7 + 0.6 * Math.min(1, Math.max(0, illum));

      img.data[idx] = Math.min(255, cr * factor);
      img.data[idx + 1] = Math.min(255, cg * factor);
      img.data[idx + 2] = Math.min(255, cb * factor);
      img.data[idx + 3] = 255;
    }
  }

  ctx.putImageData(img, 0, 0);
  return canvas.toDataURL();
}

/** Подгоняет вид под границы тайла и фиксирует maxBounds. */
function MapInit({ bounds }: { bounds: L.LatLngBoundsExpression }) {
  const map = useMap();
  useEffect(() => {
    // Пересчёт размеров + подгонка под тайл. ResizeObserver чинит гонку, когда
    // контейнер ещё не получил высоту на момент монтирования, и рефитит при
    // изменении размера (например, вход во весь экран).
    const fit = () => {
      map.invalidateSize(false);
      map.fitBounds(bounds, { padding: [6, 6], animate: false });
    };
    fit();
    map.setMaxBounds(bounds);
    const observer = new ResizeObserver(fit);
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map, bounds]);
  return null;
}

/** Ловит клик по карте и отдаёт точку тайла [row, col]. */
function MapClickHandler({
  size,
  onClick,
}: {
  size: number;
  onClick: (point: TilePoint) => void;
}) {
  useMapEvents({
    click(e) {
      // latLng = [size - row, col] ⇒ row = size - lat, col = lng.
      onClick([size - e.latlng.lat, e.latlng.lng]);
    },
  });
  return null;
}

/**
 * Оставшийся плановый A*-маршрут с разовой анимацией прорисовки.
 *
 * Анимация stroke-dashoffset запускается один раз на маршрут (ключ routeKey);
 * при сжатии оставшегося сегмента по мере полёта позиции обновляются без
 * повторной анимации — пунктирный inline-стиль сохраняется на элементе.
 */
function PlannedRoute({
  positions,
  routeKey,
}: {
  positions: [number, number][];
  routeKey: string;
}) {
  const ref = useRef<L.Polyline | null>(null);
  const animatedKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (animatedKeyRef.current === routeKey) return;
    const layer = ref.current;
    if (!layer || positions.length < 2) return;
    const path = layer.getElement() as SVGPathElement | null;
    if (!path) return;

    const len = path.getTotalLength();
    if (!len) return;
    animatedKeyRef.current = routeKey;

    // Старт: линия скрыта (offset = длина), затем «прорисовка» к 0.
    path.style.transition = 'none';
    path.style.strokeDasharray = `${len}`;
    path.style.strokeDashoffset = `${len}`;
    void path.getBoundingClientRect();
    path.style.transition = 'stroke-dashoffset 1.2s ease-out';
    path.style.strokeDashoffset = '0';

    // После прорисовки — финальный пунктир.
    const onEnd = () => {
      path.style.transition = 'none';
      path.style.strokeDasharray = '8 8';
      path.style.strokeDashoffset = '0';
    };
    path.addEventListener('transitionend', onEnd, { once: true });
    return () => path.removeEventListener('transitionend', onEnd);
  }, [positions, routeKey]);

  return (
    <Polyline
      ref={ref}
      positions={positions}
      pathOptions={{
        color: COLOR_PLAN,
        weight: 2,
        opacity: 0.95,
        className: 'swarm-plan-path',
      }}
    />
  );
}

/**
 * Карта рельефа DEM-тайла со следами роя в координатах тайла.
 *
 * CRS.Simple: latLng(y, x). Пиксель тайла [row, col] (row растёт ВНИЗ)
 * отображается как latLng = [size - row, col] — отражаем row, потому что
 * ImageOverlay с bounds [[0,0],[size,size]] кладёт верх-лево изображения в
 * северо-запад (y = size, x = 0). Через toLatLng прогоняются ВСЕ точки —
 * следы, иконки бортов и хореография миссии совпадают с рельефом. Клик
 * обратно переводится в [row, col] как row = size - lat, col = lng.
 */
export function TerrainSwarmMap({
  name,
  heights,
  size,
  zMin,
  zMax,
  drones,
  mission,
  onTerrainClick,
  className,
  children,
}: TerrainSwarmMapProps) {
  // Границы карты = весь тайл.
  const bounds = useMemo<L.LatLngBoundsExpression>(
    () => [
      [0, 0],
      [size, size],
    ],
    [size],
  );

  // Фон рисуется один раз на загруженные heights (ключ — name).
  const terrainUrl = useMemo(
    () => renderTerrain(heights, zMin, zMax),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [name],
  );

  // [row, col] → latLng [size - row, col] (отражение row под ImageOverlay).
  const toLatLng = (point: TilePoint): [number, number] => [
    size - point[0],
    point[1],
  ];

  // Разбиение планового маршрута на пройдено/осталось по позиции борта миссии.
  const missionDrone = mission
    ? (drones.find((d) => d.id === mission.droneId) ?? null)
    : null;

  let passedPath: [number, number][] = [];
  let remainingPath: [number, number][] = [];
  let routeKey = '';
  if (mission && mission.route.length > 1) {
    const ref: TilePoint = missionDrone
      ? [missionDrone.row, missionDrone.col]
      : mission.start;
    const idx = nearestRouteIndex(mission.route, ref);
    passedPath = mission.route.slice(0, idx + 1).map(toLatLng);
    remainingPath = mission.route.slice(idx).map(toLatLng);
    routeKey = `${mission.droneId}:${mission.startedAt}`;
  }

  return (
    <div className={cn(styles.wrap, className)}>
      <MapContainer
        crs={L.CRS.Simple}
        bounds={bounds}
        className={styles.map}
        attributionControl={false}
        zoomControl
        zoomSnap={0}
        scrollWheelZoom
        doubleClickZoom
      >
        <MapInit bounds={bounds} />

        {/* Фон-рельеф из локальных высот. */}
        {terrainUrl && <ImageOverlay url={terrainUrl} bounds={bounds} />}

        {/* Клик по рельефу → произвольная цель миссии. */}
        {onTerrainClick && (
          <MapClickHandler size={size} onClick={onTerrainClick} />
        )}

        {/* ─── Хореография миссии: маршрут (пройдено/осталось) + старт/цель ─── */}
        {mission && (
          <>
            {passedPath.length > 1 && (
              <Polyline
                positions={passedPath}
                pathOptions={{
                  color: COLOR_PASSED,
                  weight: 1.5,
                  opacity: 0.7,
                  className: 'swarm-plan-path',
                }}
              />
            )}
            {remainingPath.length > 1 && (
              <PlannedRoute positions={remainingPath} routeKey={routeKey} />
            )}
            <Marker position={toLatLng(mission.start)} icon={START_ICON}>
              <Tooltip direction="top" offset={[0, -12]}>
                Старт
              </Tooltip>
            </Marker>
            <Marker position={toLatLng(mission.goal)} icon={GOAL_ICON}>
              <Tooltip direction="top" offset={[0, -12]}>
                Цель
              </Tooltip>
            </Marker>
          </>
        )}

        {/* Следы est/truth остаются реактивными (1 Гц). */}
        {drones.map((d) => {
          const isTrn = d.src === 'TRN';
          return (
            <Fragment key={d.id}>
              {/* Эталонный след (truth) — зелёный. */}
              {d.truthTrail.length > 1 && (
                <Polyline
                  positions={d.truthTrail.map(toLatLng)}
                  pathOptions={{ color: COLOR_TRUTH, weight: 2, opacity: 0.85 }}
                />
              )}

              {/* След оценки (est) — красный; при TRN ярче/толще (расхождение). */}
              {d.estTrail.length > 1 && (
                <Polyline
                  positions={d.estTrail.map(toLatLng)}
                  pathOptions={{
                    color: COLOR_EST,
                    weight: isTrn ? 4 : 3,
                    opacity: isTrn ? 1 : 0.9,
                  }}
                />
              )}
            </Fragment>
          );
        })}

        {/* Иконки бортов — императивный слой с интерполяцией ~60fps. */}
        <SwarmDroneLayer drones={drones} size={size} />
      </MapContainer>

      {children}
    </div>
  );
}

// ─── Пример использования ────────────────────────────────
// const { heights, size, zMin, zMax, loading } = useTileTerrain(tileName);
// const { drones, heatmap, setFocus } = useSwarmTelemetry();
// const { mission, startMission } = useMissionChoreography({ onFocus: setFocus });
// const sector = drones.filter((d) => d.group === 'op-iidea-1');
// {!loading && (
//   <TerrainSwarmMap
//     name={tileName}
//     heights={heights}
//     size={size}
//     zMin={zMin}
//     zMax={zMax}
//     drones={sector}
//     mission={mission}
//     onTerrainClick={(p) => focus && startMission(focus, p)}
//   >
//     <HeatmapInset heatmap={heatmap} />
//   </TerrainSwarmMap>
// )}
