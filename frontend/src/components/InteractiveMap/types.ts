import type L from 'leaflet';

/** Географическая координата в формате [широта, долгота]. */
export type LatLon = [number, number];

/** Точка на карте с опциональной подписью. */
export interface MapMarker {
  lat: number;
  lon: number;
  label?: string;
}

export interface InteractiveMapProps {
  /** Центр карты. По умолчанию — район демо-данных (северо-запад Москвы). */
  center?: LatLon;
  /** Начальный зум. */
  zoom?: number;
  /** Высота блока (CSS-значение или число px). По умолчанию 500px. */
  height?: string | number;
  /** Маркеры с попапами. */
  markers?: MapMarker[];
  /** Линия маршрута БПЛА (красная). */
  trajectory?: LatLon[];
  /** Доп. класс на внешний контейнер. */
  className?: string;
  /** Оверлеи поверх карты (телеметрия, кнопки и т.п.). */
  children?: React.ReactNode;
  /** Дополнительные слои внутри MapContainer (Polyline, FitBounds и т.п.). */
  mapChildren?: React.ReactNode;
  /** Ref на экземпляр Leaflet Map (для программного управления видом). */
  mapRef?: React.Ref<L.Map | null>;
}
