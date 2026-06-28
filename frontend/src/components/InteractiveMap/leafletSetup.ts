import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';

/**
 * Фикс известного бага leaflet с иконками маркеров в сборщиках (vite/webpack):
 * leaflet строит пути к картинкам относительно CSS, и в бандле они ломаются.
 * Удаляем встроенный резолвер пути и явно подставляем импортированные ассеты.
 */
delete (L.Icon.Default.prototype as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});
