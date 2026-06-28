import { useRef } from 'react';
import { MapContainer, Marker, Polyline, Popup } from 'react-leaflet';
import type L from 'leaflet';
import 'leaflet/dist/leaflet.css';

import { cn } from '@/utils';
import './leafletSetup';
import { MapTileLayers } from './MapTileLayers';
import type { InteractiveMapProps, LatLon } from './types';
import styles from './InteractiveMap.module.scss';

/** Центр по умолчанию — согласован с демо-данными FlightMap. */
export const DEFAULT_CENTER: LatLon = [55.9, 37.42];
export const DEFAULT_ZOOM = 11;

const TRAJECTORY_COLOR = '#f15c63';

/**
 * Базовая интерактивная карта: pan / zoom (колесо + кнопки) / двойной клик /
 * переключатель слоёв OpenTopoMap / OSM / Esri.
 */
export function InteractiveMap({
  center = DEFAULT_CENTER,
  zoom = DEFAULT_ZOOM,
  height = '500px',
  markers,
  trajectory,
  className,
  children,
  mapChildren,
  mapRef: externalMapRef,
}: InteractiveMapProps) {
  const internalRef = useRef<L.Map | null>(null);
  const mapRef = externalMapRef ?? internalRef;

  const resolvedHeight = typeof height === 'number' ? `${height}px` : height;
  const showDemoMarker = !markers?.length && !trajectory?.length;

  return (
    <div className={cn(styles.wrap, className)} style={{ height: resolvedHeight }}>
      <MapContainer
        ref={mapRef}
        center={center}
        zoom={zoom}
        scrollWheelZoom
        doubleClickZoom
        className={styles.map}
      >
        <MapTileLayers />

        {/* Красная линия маршрута БПЛА */}
        {trajectory && trajectory.length > 1 && (
          <Polyline
            positions={trajectory}
            pathOptions={{ color: TRAJECTORY_COLOR, weight: 4 }}
          />
        )}

        {/* Пользовательские маркеры */}
        {markers?.map((m, i) => (
          <Marker key={`${m.lat}-${m.lon}-${i}`} position={[m.lat, m.lon]}>
            {m.label ? <Popup>{m.label}</Popup> : null}
          </Marker>
        ))}

        {/* Демо-маркер в центре, если данных нет */}
        {showDemoMarker && (
          <Marker position={center}>
            <Popup>Центр карты</Popup>
          </Marker>
        )}

        {mapChildren}
      </MapContainer>

      {children}
    </div>
  );
}
