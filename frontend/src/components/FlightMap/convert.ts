import type { LatLon } from './types';

/**
 * Заглушка-конвертер локальных/пиксельных координат в географические [lat, lon].
 *
 * Если траектории приходят не в широте/долготе, а в локальной системе
 * (метры от точки старта, пиксели кадра и т.п.) — реализуйте здесь геопривязку:
 * сдвиг/масштаб/поворот относительно опорной точки. Сейчас возвращает вход
 * как есть.
 *
 * @example
 *   const geo = points.map((p) => convertToLatLon(p));
 */
export function convertToLatLon(point: LatLon): LatLon {
  // TODO: подставить реальную геопривязку (origin + scale + rotation).
  return point;
}
