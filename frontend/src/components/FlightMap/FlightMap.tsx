import { Fragment, useEffect, useMemo, useRef } from 'react';
import { Polyline, CircleMarker, Marker, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';

import { cn } from '@/utils';
import { LocateIcon } from '@/components/icons';
import { InteractiveMap } from '@/components/InteractiveMap';
import { startIcon } from './startIcon';
import { DEMO_TRAJECTORIES, DEFAULT_CENTER, DEFAULT_ZOOM } from './demoData';
import type { FlightMapProps, LatLon, Trajectory } from './types';
import styles from './FlightMap.module.scss';

// ─── Цвета слоёв траекторий ──────────────────────────────
const COLOR_ESTIMATE = '#f15c63'; // оценка алгоритма (основная)
const COLOR_TRUTH = '#2fc98b'; // эталон
const COLOR_GPS = '#3b8cff'; // GPS-фиксы

/** Длина пути по точкам в километрах (формула гаверсинуса). */
function pathLengthKm(points: LatLon[]): number {
  const R = 6371; // радиус Земли, км
  let total = 0;
  for (let i = 1; i < points.length; i++) {
    const [lat1, lon1] = points[i - 1];
    const [lat2, lon2] = points[i];
    const dLat = ((lat2 - lat1) * Math.PI) / 180;
    const dLon = ((lon2 - lon1) * Math.PI) / 180;
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos((lat1 * Math.PI) / 180) *
        Math.cos((lat2 * Math.PI) / 180) *
        Math.sin(dLon / 2) ** 2;
    total += 2 * R * Math.asin(Math.sqrt(a));
  }
  return total;
}

/** Средняя ошибка оценки относительно эталона в метрах (RMS). */
function meanErrorMeters(estimate: LatLon[], truth?: LatLon[]): number | null {
  if (!truth || !truth.length) return null;
  const n = Math.min(estimate.length, truth.length);
  if (!n) return null;
  let sumSq = 0;
  for (let i = 0; i < n; i++) {
    const a = L.latLng(estimate[i]);
    const b = L.latLng(truth[i]);
    const d = a.distanceTo(b); // метры
    sumSq += d * d;
  }
  return Math.sqrt(sumSq / n);
}

/**
 * Подгоняет вид карты под все точки траекторий.
 * Срабатывает при монтировании и смене данных.
 */
function FitBounds({ bounds }: { bounds: L.LatLngBounds | null }) {
  const map = useMap();
  useEffect(() => {
    if (bounds && bounds.isValid()) {
      map.fitBounds(bounds, { padding: [40, 40] });
    }
  }, [bounds, map]);
  return null;
}

/** Все точки одной траектории (для расчёта общих границ). */
function trajectoryPoints(t: Trajectory): LatLon[] {
  return [...(t.truth ?? []), ...t.estimate, ...(t.gpsFixes ?? [])];
}

/**
 * Интерактивная карта с траекториями полётов БПЛА.
 * Надстройка над InteractiveMap: несколько траекторий, легенда, recenter.
 */
export function FlightMap({
  trajectories = DEMO_TRAJECTORIES,
  height = '100%',
  center = DEFAULT_CENTER,
  zoom = DEFAULT_ZOOM,
  className,
  children,
}: FlightMapProps) {
  const mapRef = useRef<L.Map | null>(null);

  // Общие границы всех траекторий — для авто-подгонки и кнопки «к траектории».
  const bounds = useMemo(() => {
    const all = trajectories.flatMap(trajectoryPoints);
    return all.length ? L.latLngBounds(all) : null;
  }, [trajectories]);

  const recenter = () => {
    if (mapRef.current && bounds && bounds.isValid()) {
      mapRef.current.fitBounds(bounds, { padding: [40, 40] });
    }
  };

  return (
    <InteractiveMap
      center={center}
      zoom={zoom}
      height={height}
      className={cn(className)}
      mapRef={mapRef}
      mapChildren={
        <>
          <FitBounds bounds={bounds} />

          {trajectories.map((t) => {
            const lengthKm = pathLengthKm(t.estimate);
            const errorM = meanErrorMeters(t.estimate, t.truth);

            return (
              <Fragment key={t.id}>
                {t.truth && t.truth.length > 1 && (
                  <Polyline
                    positions={t.truth}
                    pathOptions={{ color: COLOR_TRUTH, weight: 3, opacity: 0.9 }}
                  />
                )}

                <Polyline
                  positions={t.estimate}
                  pathOptions={{ color: COLOR_ESTIMATE, weight: 4 }}
                >
                  <Popup>
                    <div className={styles.popup}>
                      <strong>{t.name}</strong>
                      <span>Длина: {lengthKm.toFixed(2)} км</span>
                      <span>
                        Ошибка:{' '}
                        {errorM != null ? `${errorM.toFixed(0)} м (RMS)` : 'нет эталона'}
                      </span>
                    </div>
                  </Popup>
                </Polyline>

                {(t.gpsFixes ?? []).map((p, i) => (
                  <CircleMarker
                    key={`${t.id}-gps-${i}`}
                    center={p}
                    radius={5}
                    pathOptions={{
                      color: '#fff',
                      weight: 1.5,
                      fillColor: COLOR_GPS,
                      fillOpacity: 1,
                    }}
                  >
                    <Popup>GPS-фикс · {t.name}</Popup>
                  </CircleMarker>
                ))}

                {t.estimate.length > 0 && (
                  <Marker position={t.estimate[0]} icon={startIcon}>
                    <Popup>
                      <div className={styles.popup}>
                        <strong>Старт · {t.name}</strong>
                        <span>Длина: {lengthKm.toFixed(2)} км</span>
                      </div>
                    </Popup>
                  </Marker>
                )}
              </Fragment>
            );
          })}
        </>
      }
    >
      <button
        type="button"
        className={styles.recenter}
        onClick={recenter}
        aria-label="Вернуться к траектории"
        title="Вернуться к траектории"
      >
        <LocateIcon size={16} />
      </button>

      <div className={styles.legend}>
        <span className={styles.legendItem}>
          <span className={styles.lineRed} />
          Оценка
        </span>
        <span className={styles.legendItem}>
          <span className={styles.lineGreen} />
          Эталон
        </span>
        <span className={styles.legendItem}>
          <span className={styles.dotBlue} />
          GPS-фикс
        </span>
      </div>

      {children}
    </InteractiveMap>
  );
}
