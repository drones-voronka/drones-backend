import type { LatLon, Trajectory } from './types';

/**
 * Демо-данные, чтобы карта работала «из коробки».
 * Координаты — район к северо-западу от Москвы (озёра, лес, рельеф —
 * хорошо видно на топографическом слое). Замените на реальные данные
 * через проп `trajectories`.
 */

/**
 * Строит истинную траекторию (плавная дуга) и оценку алгоритма
 * (та же траектория с детерминированным «дрейфом», как будто без GPS).
 */
function makeFlight(
  start: LatLon,
  end: LatLon,
  steps: number,
  drift: number,
  seed: number,
): { truth: LatLon[]; estimate: LatLon[]; gpsFixes: LatLon[] } {
  const truth: LatLon[] = [];
  const estimate: LatLon[] = [];
  const gpsFixes: LatLon[] = [];

  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    // Плавная дуга между началом и концом (синусоидальный изгиб вбок).
    const bow = Math.sin(t * Math.PI) * 0.04;
    const lat = start[0] + (end[0] - start[0]) * t + bow;
    const lon = start[1] + (end[1] - start[1]) * t + bow * 0.6;
    truth.push([lat, lon]);

    // Оценка «уплывает» в середине пути (там, где нет GPS) и сходится к концам.
    const noise = Math.sin(t * Math.PI) * drift * Math.sin(seed + t * 9);
    estimate.push([lat + noise, lon - noise * 0.8]);

    // GPS-фиксы — только на старте, в конце и парой точек по маршруту.
    if (i === 0 || i === steps || i === Math.round(steps * 0.25) || i === Math.round(steps * 0.8)) {
      gpsFixes.push([lat, lon]);
    }
  }

  return { truth, estimate, gpsFixes };
}

const flightA = makeFlight([55.93, 37.18], [56.05, 37.52], 40, 0.012, 1.3);
const flightB = makeFlight([55.86, 37.62], [55.74, 37.34], 36, 0.009, 4.1);
const flightC = makeFlight([55.99, 37.36], [55.82, 37.46], 44, 0.015, 2.7);

export const DEMO_TRAJECTORIES: Trajectory[] = [
  {
    id: 'd1',
    name: 'CX-211 «Сокол»',
    ...flightA,
  },
  {
    id: 'd2',
    name: 'VX-07 «Стриж»',
    ...flightB,
  },
  {
    id: 'd3',
    name: 'HK-340 «Беркут»',
    ...flightC,
  },
];

/** Центр по умолчанию (если траекторий нет). */
export const DEFAULT_CENTER: LatLon = [55.9, 37.42];
export const DEFAULT_ZOOM = 11;
