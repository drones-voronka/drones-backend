/**
 * Синтетическая телеметрия стенда: поля, которых нет в swarm-потоке
 * (заряд, износ, прогресс миссии, фаза колебаний), эволюционируют во времени,
 * но детерминированно засеяны по id борта. Состав парка зеркалит бэкенд
 * (`services/app/app/demo_data.py`): 12 бортов, 3 оператора, режим patrol/idle.
 */

/** Оператор-владелец сектора (поле g в кадре роя). */
export type OperatorId = 'op-iidea-1' | 'op-iidea-2' | 'op-iidea-3';

/** Статический паспорт борта (неизменная часть). */
export interface FleetDef {
  id: string;
  /** Порядковый индекс 0..11. */
  idx: number;
  /** Отображаемое имя борта. */
  name: string;
  /** Код модели бэкенда. */
  modelCode: string;
  /** Человекочитаемая модель. */
  model: string;
  /** Оператор/сектор. */
  operator: OperatorId;
  /** Патрульный борт (двигается по маршруту) либо дежурный. */
  patrol: boolean;
}

/** Изменяемая синтетическая телеметрия борта. */
export interface Synth {
  battery: number;
  wear: number;
  progress: number;
  phase: number;
  gnssLosses: number;
}

const OPERATORS: OperatorId[] = ['op-iidea-1', 'op-iidea-2', 'op-iidea-3'];

const MODEL_LABEL: Record<string, string> = {
  'orlan-10': 'Орлан-10',
  'zala-421': 'ЗАЛА 421-16',
  'supercam-350': 'Суперкам S350',
};

/** Имя сектора оператора для подписей миссий/инцидентов. */
export const SECTOR_LABEL: Record<OperatorId, string> = {
  'op-iidea-1': 'Кавказ',
  'op-iidea-2': 'Горный хребет',
  'op-iidea-3': 'Алтай',
};

// Код модели по индексу
function modelFor(idx: number): string {
  if (idx < 6) return 'orlan-10';
  if (idx < 9) return 'zala-421';
  return 'supercam-350';
}

/** Статический паспорт всех 12 бортов стенда. */
export const FLEET: FleetDef[] = Array.from({ length: 12 }, (_, idx) => {
  const modelCode = modelFor(idx);
  return {
    id: `uav-${idx + 1}`,
    idx,
    name: `БВС-${String(idx + 1).padStart(2, '0')}`,
    modelCode,
    model: MODEL_LABEL[modelCode],
    operator: OPERATORS[Math.floor(idx / 4)],
    patrol: idx % 4 < 2,
  };
});

// Детерминированный сид
function seed(id: string): number {
  let h = 0;
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h;
}

/** Стартовая синтетика для всех бортов (засеяна по id). */
export function initSynth(): Map<string, Synth> {
  const map = new Map<string, Synth>();
  for (const def of FLEET) {
    const h = seed(def.id);
    map.set(def.id, {
      battery: 48 + (h % 47),
      wear: 8 + (h % 24),
      progress: h % 100,
      phase: (h % 100) / 10,
      gnssLosses: 0,
    });
  }
  return map;
}

// Шаг во времени
export function advanceSynth(map: Map<string, Synth>): void {
  for (const def of FLEET) {
    const s = map.get(def.id);
    if (!s) continue;
    s.battery -= def.patrol ? 0.16 : 0.05;
    if (s.battery < 8) s.battery = 100;
    if (def.patrol) {
      s.progress += 0.9;
      if (s.progress > 100) s.progress = 2;
    }
  }
}

/** Высота борта (м) по фазе и времени; дежурный — 0. */
export function altitudeOf(def: FleetDef, s: Synth, t: number): number {
  if (!def.patrol) return 0;
  return Math.round(118 + 26 * Math.sin(s.phase + t * 0.3));
}

/** Скорость борта (км/ч) по фазе и времени; дежурный — 0. */
export function speedOf(def: FleetDef, s: Synth, t: number): number {
  if (!def.patrol) return 0;
  return Math.round(41 + 5 * Math.sin(s.phase * 1.3 + t * 0.4));
}
