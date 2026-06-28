/**
 * Единый источник «живого» стенда: открывает один swarm-WS, раз в полтора
 * секунды двигает синтетическую телеметрию (заряд/прогресс), ловит переходы
 * GNSS↔TRN (журнал действий + счётчик потерь GNSS) и отдаёт деривированную
 * модель всем экранам через контекст. Один сокет на всё приложение.
 */
import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import { useSwarmTelemetry, type LiveDrone, type SwarmTelemetry } from '@/features/telemetry';
import type { ActionLogEntry, Mission } from '@/features/dashboard/types';

import { advanceSynth, initSynth, FLEET, SECTOR_LABEL, type Synth } from './synthetic';
import {
  deriveStandModel,
  buildUserMission,
  buildAnalytics,
  techConditionNow,
  navReliabilityNow,
  type StandModel,
  type NewMissionInput,
  type FleetAnalytics,
} from './model';

/** Значение контекста: сырой рой + живая модель + журнал. */
export interface StandValue extends StandModel {
  swarm: SwarmTelemetry;
  connected: boolean;
  actionLog: ActionLogEntry[];
  /** Живая аналитика парка (графики страницы «Дроны»). */
  analytics: FleetAnalytics;
  /** Регистрирует миссию из визарда — она появляется на «Главной». */
  createMission: (input: NewMissionInput) => void;
}

/** Длина окна истории метрик (7 точек графика). */
const HISTORY_LEN = 7;

export const StandContext = createContext<StandValue | null>(null);

/** Шаг синтетики, мс. */
const SYNTH_INTERVAL = 1500;
/** Максимум записей журнала. */
const LOG_CAP = 9;

const SEED_LOG: ActionLogEntry[] = [
  {
    id: 'seed-1',
    time: '—',
    operator: 'Система',
    action: 'Стенд инициализирован',
    target: 'Звено Альфа',
    status: { label: 'Готово', tone: 'normal' },
  },
];

// Время ЧЧ:ММ
function clock(): string {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export function StandProvider({ children }: { children: ReactNode }) {
  const swarm = useSwarmTelemetry();
  const synthRef = useRef<Map<string, Synth>>(initSynth());
  const prevSrcRef = useRef<Map<string, LiveDrone['src']>>(new Map());
  const seqRef = useRef(0);
  const techHistRef = useRef<number[]>(Array(HISTORY_LEN).fill(88));
  const navHistRef = useRef<number[]>(Array(HISTORY_LEN).fill(96));
  const [tick, setTick] = useState(0);
  const [actionLog, setActionLog] = useState<ActionLogEntry[]>(SEED_LOG);
  const [userMissions, setUserMissions] = useState<Mission[]>([]);

  // Регистрация миссии из визарда
  const createMission = useCallback((input: NewMissionInput) => {
    seqRef.current += 1;
    const mission = buildUserMission(input, seqRef.current);
    setUserMissions((list) => [mission, ...list].slice(0, 6));
    setActionLog((log) =>
      [
        {
          id: `log-mission-${mission.id}`,
          time: clock(),
          operator: 'Оператор',
          action: 'Создана и запущена миссия',
          target: `${mission.code} · ${input.droneName}`,
          status: { label: 'В работе', tone: 'normal' as const },
        },
        ...log,
      ].slice(0, LOG_CAP),
    );
  }, []);

  // Шаг синтетики
  useEffect(() => {
    const timer = setInterval(() => {
      advanceSynth(synthRef.current);
      setUserMissions((list) =>
        list.map((m) =>
          m.progress >= 100
            ? m
            : { ...m, progress: Math.min(100, m.progress + 2) },
        ),
      );
      setTick((x) => x + 1);
    }, SYNTH_INTERVAL);
    return () => clearInterval(timer);
  }, []);

  // Переходы GNSS↔TRN
  useEffect(() => {
    const prev = prevSrcRef.current;
    const events: ActionLogEntry[] = [];
    for (const d of swarm.drones) {
      const before = prev.get(d.id);
      if (before && before !== d.src) {
        const def = FLEET.find((f) => f.id === d.id);
        const name = def?.name ?? d.id;
        const sector = def ? SECTOR_LABEL[def.operator] : '';
        if (d.src === 'TRN') {
          const s = synthRef.current.get(d.id);
          if (s) s.gnssLosses += 1;
          events.push({
            id: `log-${d.id}-trn-${Date.now()}`,
            time: clock(),
            operator: 'Система',
            action: 'Потеря GNSS — включена terrain-навигация',
            target: `${name} · ${sector}`,
            status: { label: 'TRN активна', tone: 'warning' },
          });
        } else {
          events.push({
            id: `log-${d.id}-gnss-${Date.now()}`,
            time: clock(),
            operator: 'Система',
            action: 'GNSS восстановлен',
            target: `${name} · ${sector}`,
            status: { label: 'Норма', tone: 'normal' },
          });
        }
      }
      prev.set(d.id, d.src);
    }
    if (events.length) {
      setActionLog((log) => [...events.reverse(), ...log].slice(0, LOG_CAP));
    }
  }, [swarm.drones]);

  const model = useMemo(() => {
    const live = new Map(swarm.drones.map((d) => [d.id, d]));
    return deriveStandModel(live, synthRef.current, tick, userMissions);
  }, [swarm.drones, tick, userMissions]);

  // Прокрутка истории метрик раз в тик синтетики.
  useEffect(() => {
    const pushCapped = (buf: number[], v: number) => {
      buf.push(v);
      if (buf.length > HISTORY_LEN) buf.shift();
    };
    pushCapped(techHistRef.current, techConditionNow(model.fleet));
    pushCapped(navHistRef.current, navReliabilityNow(model.fleet));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick]);

  const analytics = useMemo(
    () => buildAnalytics(model.fleet, techHistRef.current, navHistRef.current),
    [model.fleet],
  );

  const value = useMemo<StandValue>(
    () => ({
      ...model,
      swarm,
      connected: swarm.connected,
      actionLog,
      analytics,
      createMission,
    }),
    [model, swarm, actionLog, analytics, createMission],
  );

  return <StandContext.Provider value={value}>{children}</StandContext.Provider>;
}
