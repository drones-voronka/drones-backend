import { FLEET_HEALTH } from '@/features/dashboard/mockData';

import type {
  BatteryRange,
  ChartPoint,
  DroneDetail,
  DroneKpi,
  DroneRow,
  SensorHealth,
} from './types';

export const TOTAL_DRONES = FLEET_HEALTH.total;

export const DRONE_KPIS: DroneKpi[] = [
  {
    id: 'total',
    label: 'Всего дронов',
    value: String(FLEET_HEALTH.total),
    tone: 'info',
    icon: 'total',
  },
  {
    id: 'ready',
    label: 'Готовы к вылету',
    value: String(FLEET_HEALTH.ready),
    tone: 'normal',
    icon: 'ready',
  },
  {
    id: 'in-mission',
    label: 'В миссиях',
    value: '28',
    tone: 'normal',
    icon: 'in-mission',
  },
  {
    id: 'maintenance',
    label: 'На обслуживании',
    value: String(FLEET_HEALTH.maintenance),
    tone: 'warning',
    icon: 'maintenance',
  },
  {
    id: 'unavailable',
    label: 'Недоступны',
    value: String(FLEET_HEALTH.inactive),
    tone: 'critical',
    icon: 'unavailable',
  },
  {
    id: 'readiness',
    label: 'Средняя готовность',
    value: `${FLEET_HEALTH.averageCharge}%`,
    tone: 'normal',
    icon: 'readiness',
    progress: FLEET_HEALTH.averageCharge,
  },
  {
    id: 'navigation',
    label: 'Навигационная надёжность',
    value: '91%',
    tone: 'warning',
    icon: 'navigation',
    progress: 91,
  },
];

export const TECHNICAL_CONDITION: ChartPoint[] = [
  { label: 'Янв', value: 82 },
  { label: 'Фев', value: 78 },
  { label: 'Мар', value: 71 },
  { label: 'Апр', value: 76 },
  { label: 'Май', value: 84 },
  { label: 'Июн', value: 88 },
];

export const BATTERY_RANGES: BatteryRange[] = [
  { label: '0–20%', count: 3 },
  { label: '20–40%', count: 5 },
  { label: '40–60%', count: 11 },
  { label: '60–80%', count: 17 },
  { label: '80–100%', count: 28 },
];

export const SENSOR_HEALTH: SensorHealth = {
  total: FLEET_HEALTH.total,
  ok: 51,
  warning: 9,
  error: 4,
};

export const NAVIGATION_RELIABILITY: ChartPoint[] = [
  { label: 'Пн', value: 87 },
  { label: 'Вт', value: 85 },
  { label: 'Ср', value: 91 },
  { label: 'Чт', value: 79 },
  { label: 'Пт', value: 76 },
  { label: 'Сб', value: 78 },
  { label: 'Вс', value: 86 },
];

export const ALL_DRONES: DroneRow[] = [
  {
    id: 'dr-024',
    name: 'DR-024 Falcon',
    model: 'Falcon X2',
    status: 'in-mission',
    battery: 68,
    lastMission: 'M-284',
    wear: 18,
    navigation: { label: 'confidence 91%', tone: 'normal' },
    incident: { type: 'text', value: '0 инцидентов' },
    gnssLosses: '1 потеря',
    avgTimeWithoutGnss: '3 мин',
    avgError: '±7 м',
  },
  {
    id: 'dr-031-a',
    name: 'DR-031 Hawk',
    model: 'Hawk Pro',
    status: 'warning',
    battery: 54,
    lastMission: 'M-279',
    wear: 27,
    navigation: { label: 'confidence 48%', tone: 'warning' },
    incident: { label: '1 риск', tone: 'warning' },
    gnssLosses: '4 потери',
    avgTimeWithoutGnss: '11 мин',
    avgError: '±18 м',
  },
  {
    id: 'dr-018',
    name: 'DR-018 Falcon',
    model: 'Falcon X2',
    status: 'incident',
    battery: 39,
    lastMission: 'M-271',
    wear: 22,
    navigation: { label: 'связь недоступна', tone: 'critical' },
    incident: { label: 'потеря связи', tone: 'critical' },
    gnssLosses: '—',
    avgTimeWithoutGnss: '—',
    avgError: '—',
  },
  {
    id: 'dr-008',
    name: 'DR-008 Falcon',
    model: 'Falcon X1',
    status: 'ready',
    battery: 92,
    lastMission: 'M-256',
    wear: 14,
    navigation: { label: 'confidence 98%', tone: 'normal' },
    incident: { type: 'text', value: 'нет' },
    gnssLosses: '0',
    avgTimeWithoutGnss: '0 мин',
    avgError: '±4 м',
  },
  {
    id: 'dr-017',
    name: 'DR-017 Mavic',
    model: 'Mavic Scout',
    status: 'in-mission',
    battery: 78,
    lastMission: 'M-261',
    wear: 11,
    navigation: { label: 'confidence 94%', tone: 'normal' },
    incident: { type: 'text', value: '0 инцидентов' },
    gnssLosses: '0',
    avgTimeWithoutGnss: '1 мин',
    avgError: '±5 м',
  },
  {
    id: 'dr-031-b',
    name: 'DR-031 Hawk',
    model: 'Hawk Pro',
    status: 'warning',
    battery: 54,
    lastMission: 'M-279',
    wear: 27,
    navigation: { label: 'confidence 48%', tone: 'warning' },
    incident: { label: '1 риск', tone: 'warning' },
    gnssLosses: '4 потери',
    avgTimeWithoutGnss: '11 мин',
    avgError: '±18 м',
  },
];

export const TIME_CHART_LABELS: ChartPoint[] = [
  { label: '−30м', value: 0 },
  { label: '−25м', value: 0 },
  { label: '−20м', value: 0 },
  { label: '−15м', value: 0 },
  { label: '−10м', value: 0 },
  { label: '−5м', value: 0 },
  { label: 'сейчас', value: 0 },
];

const DR_024_BATTERY_HISTORY: ChartPoint[] = [
  { label: '−30м', value: 92 },
  { label: '−25м', value: 90 },
  { label: '−20м', value: 87 },
  { label: '−15м', value: 84 },
  { label: '−10м', value: 76 },
  { label: '−5м', value: 72 },
  { label: 'сейчас', value: 68 },
];

const DR_024_NAV_CONFIDENCE: ChartPoint[] = [
  { label: '−30м', value: 94 },
  { label: '−25м', value: 93 },
  { label: '−20м', value: 92 },
  { label: '−15м', value: 88 },
  { label: '−10м', value: 91 },
  { label: '−5м', value: 92 },
  { label: 'сейчас', value: 91 },
];

const DR_024_HOTSPOTS: DroneDetail['hotspots'] = [
  { x: 17, y: 24, tone: 'normal' },
  { x: 83, y: 24, tone: 'normal' },
  { x: 17, y: 76, tone: 'normal' },
  { x: 83, y: 76, tone: 'normal' },
  { x: 50, y: 48, tone: 'warning' },
];

const DR_024_COMPONENTS: DroneDetail['components'] = [
  { label: 'Левый передний двигатель', status: 'В норме', tone: 'normal' },
  { label: 'Правый передний двигатель', status: 'В норме', tone: 'normal' },
  { label: 'Левый задний двигатель', status: 'В норме', tone: 'normal' },
  { label: 'Правый задний двигатель', status: 'В норме', tone: 'normal' },
  { label: 'Устройство фиксации', status: 'Повреждено', tone: 'warning' },
];

function buildDefaultDetail(row: DroneRow): DroneDetail {
  const confidence = parseInt(row.navigation.label.replace(/\D/g, ''), 10) || 85;
  const batteryBase = row.battery;
  const batteryHistory: ChartPoint[] = TIME_CHART_LABELS.map((point, index) => ({
    label: point.label,
    value: Math.min(100, batteryBase + (6 - index) * 3),
  }));

  const navHistory: ChartPoint[] = TIME_CHART_LABELS.map((point, index) => ({
    label: point.label,
    value: Math.max(0, confidence - Math.abs(3 - index)),
  }));

  const incidents =
    'label' in row.incident && row.incident.tone !== 'normal'
      ? [{ label: row.incident.label, time: '09:02' }]
      : row.gnssLosses.includes('потер')
        ? [{ label: 'GNSS потерян', time: '09:02' }]
        : [];

  return {
    ...row,
    currentMission: {
      id: row.lastMission,
      title: `Миссия ${row.lastMission}`,
      eta: row.status === 'in-mission' ? 'ETA 14 мин' : '—',
    },
    telemetry: {
      altitude: row.status === 'in-mission' ? 124 : 0,
      speed: row.status === 'in-mission' ? 43 : 0,
    },
    gnss: {
      mode: 'Гибрид',
      terrain: row.status === 'ready' ? 'Отключен' : 'Активен',
      signalQuality: row.status === 'incident' ? 'Нет связи' : 'Отлично',
      navStatus:
        row.status === 'incident'
          ? 'Связь недоступна'
          : `GNSS ${row.gnssLosses.includes('потер') ? 'потерян' : 'активен'} · Terrain ${row.status === 'ready' ? 'отключена' : 'активна'} · ${confidence}%`,
    },
    incidents,
    batteryHistory,
    navConfidenceHistory: navHistory,
    components: [
      { label: 'Левый передний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Правый передний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Левый задний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Правый задний двигатель', status: 'В норме', tone: 'normal' },
      {
        label: 'Устройство фиксации',
        status: row.wear > 20 ? 'Повреждено' : 'В норме',
        tone: row.wear > 20 ? 'warning' : 'normal',
      },
    ],
    hotspots: [
      { x: 17, y: 24, tone: 'normal' },
      { x: 83, y: 24, tone: 'normal' },
      { x: 17, y: 76, tone: 'normal' },
      { x: 83, y: 76, tone: 'normal' },
      { x: 50, y: 48, tone: row.wear > 20 ? 'warning' : 'normal' },
    ],
  };
}

const DRONE_DETAILS_OVERRIDES: Partial<Record<string, Partial<DroneDetail>>> = {
  'dr-024': {
    currentMission: {
      id: 'M-284',
      title: 'Доставка в метеостанцию №7',
      eta: 'ETA 14 мин',
    },
    telemetry: { altitude: 124, speed: 43 },
    gnss: {
      mode: 'Гибрид',
      terrain: 'Активен',
      signalQuality: 'Отлично',
      navStatus: 'GNSS потерян · Terrain активна · 91%',
    },
    incidents: [{ label: 'GNSS потерян', time: '09:02' }],
    batteryHistory: DR_024_BATTERY_HISTORY,
    navConfidenceHistory: DR_024_NAV_CONFIDENCE,
    components: DR_024_COMPONENTS,
    hotspots: DR_024_HOTSPOTS,
  },
};

export function getDroneDetail(id: string): DroneDetail | null {
  const row = ALL_DRONES.find((drone) => drone.id === id);
  if (!row) return null;

  const base = buildDefaultDetail(row);
  const override = DRONE_DETAILS_OVERRIDES[id];
  return override ? { ...base, ...override } : base;
}

export const DRONE_DETAILS: Record<string, DroneDetail> = Object.fromEntries(
  ALL_DRONES.map((drone) => [drone.id, getDroneDetail(drone.id)!]),
);
