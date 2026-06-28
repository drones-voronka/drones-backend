/**
 * Деривация «живой» модели стенда: из кадра роя (live-борта) и синтетической
 * телеметрии собираем агрегаты дашборда (KPI, здоровье парка, инциденты,
 * миссии) и таблицу/детали парка. Всё чистое — никаких побочных эффектов;
 * провайдер вызывает derive на каждый кадр и тик синтетики.
 */
import { ROUTES } from '@/constants';
import type { LiveDrone } from '@/features/telemetry';
import type {
  FleetHealth,
  Incident,
  IncidentRow,
  KpiStat,
  Mission,
} from '@/features/dashboard/types';
import type {
  BatteryRange,
  ChartPoint,
  DroneDetail,
  DroneKpi,
  DroneRow,
  DroneState,
  SensorHealth,
} from '@/features/drones/types';

import {
  FLEET,
  SECTOR_LABEL,
  altitudeOf,
  speedOf,
  type FleetDef,
  type Synth,
} from './synthetic';

/** Борт стенда: паспорт + живое состояние навигации + синтетика. */
export interface FleetDrone extends FleetDef {
  present: boolean;
  src: 'GNSS' | 'TRN';
  conf: number;
  err: number;
  battery: number;
  wear: number;
  altitude: number;
  speed: number;
  progress: number;
  gnssLosses: number;
  status: DroneState;
}

/** Вход для регистрации пользовательской миссии из визарда. */
export interface NewMissionInput {
  goal: string;
  sectorLabel: string;
  droneName: string;
  durationMin: number;
  navMode: string;
}

// Сборка пользовательской миссии
export function buildUserMission(input: NewMissionInput, seq: number): Mission {
  return {
    id: `user-${seq}`,
    code: `M-${200 + seq}`,
    title: `${input.goal} · ${input.sectorLabel}`,
    type: input.goal,
    status: 'in-progress',
    progress: 1,
    eta: `${input.durationMin} мин`,
    drone: input.droneName,
  };
}

/** Полная живая модель стенда для всех экранов. */
export interface StandModel {
  fleet: FleetDrone[];
  kpi: KpiStat[];
  fleetHealth: FleetHealth;
  incidents: Incident[];
  allIncidents: IncidentRow[];
  missions: Mission[];
  droneRows: DroneRow[];
  droneKpis: DroneKpi[];
}

const TOTAL = FLEET.length;

// Сборка живого парка
function buildFleet(
  live: Map<string, LiveDrone>,
  synth: Map<string, Synth>,
  t: number,
): FleetDrone[] {
  return FLEET.map((def) => {
    const ld = live.get(def.id);
    const s = synth.get(def.id)!;
    const present = ld != null;
    const src = ld?.src ?? 'GNSS';
    const conf = ld?.conf ?? 0.94;
    const err = ld?.err ?? 0;
    const battery = Math.round(s.battery);

    let status: DroneState;
    if (!present) status = 'ready';
    else if (battery < 12) status = 'incident';
    else if (src === 'TRN') status = 'warning';
    else if (def.patrol) status = 'in-mission';
    else status = 'ready';

    return {
      ...def,
      present,
      src,
      conf,
      err,
      battery,
      wear: s.wear,
      altitude: present ? altitudeOf(def, s, t) : 0,
      speed: present ? speedOf(def, s, t) : 0,
      progress: Math.round(s.progress),
      gnssLosses: s.gnssLosses,
      status,
    };
  });
}

// KPI оперативного центра
function buildKpi(fleet: FleetDrone[], extraMissions: number): KpiStat[] {
  const airborne = fleet.filter((d) => d.present);
  const inMission = fleet.filter(
    (d) => d.status === 'in-mission' || d.status === 'warning',
  );
  const activeMissions = inMission.length + extraMissions;
  const trn = fleet.filter((d) => d.src === 'TRN' && d.present);
  const confValues = airborne.map((d) => d.conf);
  const avgConf = confValues.length
    ? Math.round((confValues.reduce((a, b) => a + b, 0) / confValues.length) * 100)
    : 0;

  return [
    {
      id: 'active-missions',
      label: 'Активные миссии',
      value: String(activeMissions),
      caption: 'Выполняются прямо сейчас',
      action: { label: 'Перейти ко всем миссиям', to: ROUTES.MISSIONS },
      tone: 'normal',
      icon: 'mission',
    },
    {
      id: 'drones-airborne',
      label: 'Дроны в воздухе',
      value: String(airborne.length),
      caption: `Из ${TOTAL} аппаратов`,
      action: { label: 'Открыть парк', to: ROUTES.DRONES },
      tone: 'normal',
      icon: 'drone',
    },
    {
      id: 'signal-lost',
      label: 'Потеря GNSS',
      value: String(trn.length),
      caption: 'Идут по рельефу (TRN)',
      action: { label: 'Проблемные аппараты', to: ROUTES.INCIDENTS },
      tone: trn.length ? 'critical' : 'normal',
      icon: 'signal-lost',
    },
    {
      id: 'nav-confidence',
      label: 'Навигационная уверенность',
      value: `${avgConf}%`,
      caption: 'Среднее по активным бортам',
      action: { label: 'Подробнее', to: ROUTES.DRONES },
      tone: avgConf < 85 ? 'warning' : 'normal',
      icon: 'navigation',
      progress: avgConf,
    },
  ];
}

// Здоровье парка
function buildFleetHealth(fleet: FleetDrone[]): FleetHealth {
  const maintenance = fleet.filter((d) => d.status === 'warning').length;
  const inactive = fleet.filter((d) => d.status === 'incident').length;
  const ready = TOTAL - maintenance - inactive;
  const averageCharge = Math.round(
    fleet.reduce((a, d) => a + d.battery, 0) / TOTAL,
  );
  return { total: TOTAL, ready, maintenance, inactive, averageCharge };
}

// Инциденты дашборда
function buildIncidents(fleet: FleetDrone[]): Incident[] {
  const items: Incident[] = [];
  for (const d of fleet) {
    if (d.status === 'incident') {
      items.push({
        id: `inc-bat-${d.id}`,
        code: d.name,
        title: 'Низкий заряд аккумулятора',
        meta: `сейчас · заряд ${d.battery}% · ${SECTOR_LABEL[d.operator]}`,
        severity: 'critical',
        secondaryAction: 'На карте',
      });
    }
  }
  for (const d of fleet) {
    if (d.status === 'warning') {
      items.push({
        id: `inc-gnss-${d.id}`,
        code: d.name,
        title: 'Потеря GNSS · Terrain-навигация активна',
        meta: `сейчас · ошибка ±${Math.round(d.err)} м · conf ${Math.round(d.conf * 100)}% · ${SECTOR_LABEL[d.operator]}`,
        severity: 'warning',
        secondaryAction: 'Трансляция',
      });
    }
  }
  return items.slice(0, 6);
}

// Инциденты для развёрнутой таблицы
function buildAllIncidents(fleet: FleetDrone[]): IncidentRow[] {
  const rows: IncidentRow[] = [];
  for (const d of fleet) {
    if (d.status === 'incident') {
      rows.push({
        id: `all-bat-${d.id}`,
        title: 'Низкий заряд',
        priority: 'high',
        status: 'open',
        mission: `M-${d.idx + 1}`,
        drone: `${d.name} ${d.model}`,
        time: 'сейчас',
        navigation: `Заряд ${d.battery}% · возврат на базу`,
        responsible: SECTOR_LABEL[d.operator],
      });
    } else if (d.status === 'warning') {
      rows.push({
        id: `all-gnss-${d.id}`,
        title: 'GNSS потерян, ведёт TRN',
        priority: 'medium',
        status: 'in-progress',
        mission: `M-${d.idx + 1}`,
        drone: `${d.name} ${d.model}`,
        time: 'сейчас',
        navigation: `Terrain активна, conf ${Math.round(d.conf * 100)}%, ошибка ±${Math.round(d.err)} м`,
        responsible: SECTOR_LABEL[d.operator],
      });
    }
  }
  return rows;
}

// Активные миссии
function buildMissions(fleet: FleetDrone[]): Mission[] {
  return fleet
    .filter((d) => d.status === 'in-mission' || d.status === 'warning')
    .map((d) => {
      const incident = d.status === 'warning';
      const left = Math.max(1, Math.round((100 - d.progress) / 6));
      return {
        id: `m-${d.id}`,
        code: `M-${d.idx + 1}`,
        title: `Патруль · ${SECTOR_LABEL[d.operator]}`,
        type: 'Патруль',
        status: incident ? 'warning' : 'in-progress',
        progress: d.progress,
        eta: `${left} мин`,
      } satisfies Mission;
    });
}

// Строки таблицы парка
function buildDroneRows(fleet: FleetDrone[]): DroneRow[] {
  return fleet.map((d) => {
    const conf = Math.round(d.conf * 100);
    const navigation =
      d.status === 'incident'
        ? { label: 'низкий заряд', tone: 'critical' as const }
        : d.src === 'TRN'
          ? { label: `TRN · conf ${conf}%`, tone: 'warning' as const }
          : { label: `confidence ${conf}%`, tone: 'normal' as const };
    const incident =
      d.status === 'incident'
        ? { label: 'низкий заряд', tone: 'critical' as const }
        : d.status === 'warning'
          ? { label: 'потеря GNSS', tone: 'warning' as const }
          : { type: 'text' as const, value: 'нет' };
    return {
      id: d.id,
      name: `${d.name} ${d.model}`,
      model: d.model,
      status: d.status,
      battery: d.battery,
      lastMission: `M-${d.idx + 1}`,
      wear: d.wear,
      navigation,
      incident,
      gnssLosses: d.gnssLosses ? `${d.gnssLosses} потерь` : '0',
      avgTimeWithoutGnss: d.src === 'TRN' ? 'сейчас' : `${d.gnssLosses ? 2 : 0} мин`,
      avgError: d.present ? `±${Math.round(d.err)} м` : '—',
    };
  });
}

// KPI страницы парка
function buildDroneKpis(fleet: FleetDrone[], health: FleetHealth): DroneKpi[] {
  const inMission = fleet.filter(
    (d) => d.status === 'in-mission' || d.status === 'warning',
  ).length;
  const airborne = fleet.filter((d) => d.present);
  const avgConf = airborne.length
    ? Math.round(
        (airborne.reduce((a, d) => a + d.conf, 0) / airborne.length) * 100,
      )
    : 0;
  return [
    { id: 'total', label: 'Всего дронов', value: String(TOTAL), tone: 'info', icon: 'total' },
    { id: 'ready', label: 'Готовы к вылету', value: String(health.ready), tone: 'normal', icon: 'ready' },
    { id: 'in-mission', label: 'В миссиях', value: String(inMission), tone: 'normal', icon: 'in-mission' },
    { id: 'maintenance', label: 'На terrain-навигации', value: String(health.maintenance), tone: 'warning', icon: 'maintenance' },
    { id: 'unavailable', label: 'Требуют внимания', value: String(health.inactive), tone: 'critical', icon: 'unavailable' },
    {
      id: 'readiness',
      label: 'Средний заряд',
      value: `${health.averageCharge}%`,
      tone: 'normal',
      icon: 'readiness',
      progress: health.averageCharge,
    },
    {
      id: 'navigation',
      label: 'Навигационная надёжность',
      value: `${avgConf}%`,
      tone: avgConf < 85 ? 'warning' : 'normal',
      icon: 'navigation',
      progress: avgConf,
    },
  ];
}

// Сборка точек графика по серии
function series(labels: string[], values: number[]): ChartPoint[] {
  return labels.map((label, i) => ({ label, value: values[i] }));
}

const HISTORY_LABELS = ['−30м', '−25м', '−20м', '−15м', '−10м', '−5м', 'сейчас'];

/** Живая аналитика парка для страницы «Дроны». */
export interface FleetAnalytics {
  batteryRanges: BatteryRange[];
  sensorHealth: SensorHealth;
  techSeries: ChartPoint[];
  navSeries: ChartPoint[];
}

// Гистограмма зарядов
function batteryRanges(fleet: FleetDrone[]): BatteryRange[] {
  const buckets = [0, 0, 0, 0, 0];
  for (const d of fleet) {
    const idx = Math.min(4, Math.floor(d.battery / 20));
    buckets[idx] += 1;
  }
  return [
    { label: '0–20%', count: buckets[0] },
    { label: '20–40%', count: buckets[1] },
    { label: '40–60%', count: buckets[2] },
    { label: '60–80%', count: buckets[3] },
    { label: '80–100%', count: buckets[4] },
  ];
}

// Здоровье датчиков
function sensorHealth(fleet: FleetDrone[]): SensorHealth {
  const warning = fleet.filter((d) => d.src === 'TRN' && d.present).length;
  const error = fleet.filter((d) => d.status === 'incident').length;
  return { total: TOTAL, ok: TOTAL - warning - error, warning, error };
}

/** Сборка аналитики парка из живого состояния и истории метрик. */
export function buildAnalytics(
  fleet: FleetDrone[],
  techHistory: number[],
  navHistory: number[],
): FleetAnalytics {
  return {
    batteryRanges: batteryRanges(fleet),
    sensorHealth: sensorHealth(fleet),
    techSeries: series(HISTORY_LABELS, techHistory),
    navSeries: series(HISTORY_LABELS, navHistory),
  };
}

/** Текущая «техническая исправность» парка, % (по износу). */
export function techConditionNow(fleet: FleetDrone[]): number {
  const avgWear = fleet.reduce((a, d) => a + d.wear, 0) / (fleet.length || 1);
  return Math.round(100 - avgWear);
}

/** Текущая навигационная надёжность парка, % (по conf активных). */
export function navReliabilityNow(fleet: FleetDrone[]): number {
  const air = fleet.filter((d) => d.present);
  if (!air.length) return 0;
  return Math.round((air.reduce((a, d) => a + d.conf, 0) / air.length) * 100);
}

/** Живая деталь борта для страницы «Дроны/:id». */
export function buildLiveDetail(d: FleetDrone): DroneDetail {
  const conf = Math.round(d.conf * 100);
  const trn = d.src === 'TRN';
  const batteryHistory = series(
    HISTORY_LABELS,
    HISTORY_LABELS.map((_, i) => Math.min(100, d.battery + (6 - i) * 3)),
  );
  const navHistory = series(
    HISTORY_LABELS,
    HISTORY_LABELS.map((_, i) => Math.max(0, conf - Math.abs(3 - i) * (trn ? 4 : 1))),
  );
  const damaged = d.wear > 22;
  return {
    id: d.id,
    name: `${d.name} ${d.model}`,
    model: d.model,
    status: d.status,
    battery: d.battery,
    lastMission: `M-${d.idx + 1}`,
    wear: d.wear,
    navigation: trn
      ? { label: `TRN · conf ${conf}%`, tone: 'warning' }
      : { label: `confidence ${conf}%`, tone: 'normal' },
    incident: trn
      ? { label: 'потеря GNSS', tone: 'warning' }
      : { type: 'text', value: 'нет' },
    gnssLosses: d.gnssLosses ? `${d.gnssLosses} потерь` : '0',
    avgTimeWithoutGnss: trn ? 'сейчас' : '0 мин',
    avgError: `±${Math.round(d.err)} м`,
    currentMission: {
      id: `M-${d.idx + 1}`,
      title: `Патруль · ${SECTOR_LABEL[d.operator]}`,
      eta: d.status === 'in-mission' || d.status === 'warning' ? `ETA ${Math.max(1, Math.round((100 - d.progress) / 6))} мин` : '—',
    },
    telemetry: { altitude: d.altitude, speed: d.speed },
    gnss: {
      mode: trn ? 'Terrain' : 'GNSS',
      terrain: trn ? 'Активен' : 'В резерве',
      signalQuality: trn ? 'GNSS недоступен' : 'Отлично',
      navStatus: trn
        ? `GNSS потерян · Terrain активна · conf ${conf}% · ошибка ±${Math.round(d.err)} м`
        : `GNSS активен · conf ${conf}%`,
    },
    incidents: trn
      ? [{ label: 'GNSS потерян', time: 'сейчас' }]
      : d.status === 'incident'
        ? [{ label: 'Низкий заряд', time: 'сейчас' }]
        : [],
    batteryHistory,
    navConfidenceHistory: navHistory,
    components: [
      { label: 'Левый передний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Правый передний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Левый задний двигатель', status: 'В норме', tone: 'normal' },
      { label: 'Правый задний двигатель', status: 'В норме', tone: 'normal' },
      {
        label: 'Устройство фиксации',
        status: damaged ? 'Повреждено' : 'В норме',
        tone: damaged ? 'warning' : 'normal',
      },
    ],
    hotspots: [
      { x: 17, y: 24, tone: 'normal' },
      { x: 83, y: 24, tone: 'normal' },
      { x: 17, y: 76, tone: 'normal' },
      { x: 83, y: 76, tone: 'normal' },
      { x: 50, y: 48, tone: damaged ? 'warning' : 'normal' },
    ],
  };
}

/** Полная деривация живой модели стенда. */
export function deriveStandModel(
  live: Map<string, LiveDrone>,
  synth: Map<string, Synth>,
  t: number,
  userMissions: Mission[] = [],
): StandModel {
  const fleet = buildFleet(live, synth, t);
  const fleetHealth = buildFleetHealth(fleet);
  return {
    fleet,
    kpi: buildKpi(fleet, userMissions.length),
    fleetHealth,
    incidents: buildIncidents(fleet),
    allIncidents: buildAllIncidents(fleet),
    missions: [...userMissions, ...buildMissions(fleet)],
    droneRows: buildDroneRows(fleet),
    droneKpis: buildDroneKpis(fleet, fleetHealth),
  };
}
