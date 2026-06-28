import L from 'leaflet';

import '@/components/InteractiveMap/leafletSetup';

/** Выделенная иконка точки старта траектории. */
export const startIcon = L.divIcon({
  className: 'flight-map-start-icon',
  html: `
    <span class="fm-start-ring"></span>
    <span class="fm-start-dot"></span>
  `,
  iconSize: [22, 22],
  iconAnchor: [11, 11],
  popupAnchor: [0, -12],
});
