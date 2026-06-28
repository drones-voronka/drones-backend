import { useCallback, useRef, useState } from 'react';
import type { LiveDrone, TilePoint } from '@/features/telemetry';
import { DEFAULT_GNSS_LOSS, sendGotoCommand } from './missionApi';

/** Фаза сценария демо-миссии. */
export type MissionPhase = 'idle' | 'planning' | 'active' | 'error';

/** Состояние активной демо-миссии. */
export interface ActiveMission {
  droneId: string;
  /** Старт = позиция борта на момент команды [row, col]. */
  start: TilePoint;
  /** Цель миссии [row, col]. */
  goal: TilePoint;
  /** Плановый A*-маршрут [row, col][] (пуст, пока считается). */
  route: TilePoint[];
  /** Метка времени старта, мс. */
  startedAt: number;
}

/** Результат хука хореографии миссии. */
export interface MissionChoreography {
  mission: ActiveMission | null;
  phase: MissionPhase;
  error: string | null;
  /** Запуск сценария: фиксирует старт, шлёт goto, рисует маршрут, ставит фокус. */
  startMission: (drone: LiveDrone, goal: TilePoint) => Promise<void>;
  /** Сброс миссии: убирает маркеры/маршрут и снимает фокус. */
  resetMission: () => void;
}

/** Автосброс миссии после старта, мс (уборка маркеров демо). */
const AUTO_RESET_MS = 90_000;

/**
 * Управление сценарием демо-миссии одного борта.
 *
 * Фиксирует старт-точку, отправляет команду goto (A*-маршрут + окно потери
 * GNSS), сохраняет полученный маршрут и через onFocus просит хитмапу TRN.
 * Новый запуск заменяет предыдущую миссию; токен отсекает гонки поздних
 * ответов. Снимает миссию по resetMission или автоматически через ~90 с.
 *
 * @example
 *   const { mission, phase, startMission, resetMission } =
 *     useMissionChoreography({ onFocus: setFocus });
 *   await startMission(focusDrone, [40, 200]);
 */
export function useMissionChoreography(opts: {
  onFocus: (id: string | null) => void;
}): MissionChoreography {
  const { onFocus } = opts;

  const [mission, setMission] = useState<ActiveMission | null>(null);
  const [phase, setPhase] = useState<MissionPhase>('idle');
  const [error, setError] = useState<string | null>(null);

  // Токен последней миссии — отсекает поздние ответы прошлых запусков.
  const tokenRef = useRef(0);
  const resetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Сброс миссии
  const resetMission = useCallback(() => {
    tokenRef.current += 1;
    if (resetTimerRef.current) {
      clearTimeout(resetTimerRef.current);
      resetTimerRef.current = null;
    }
    setMission(null);
    setPhase('idle');
    setError(null);
    onFocus(null);
  }, [onFocus]);

  // Запуск миссии
  const startMission = useCallback(
    async (drone: LiveDrone, goal: TilePoint) => {
      const token = ++tokenRef.current;
      if (resetTimerRef.current) {
        clearTimeout(resetTimerRef.current);
        resetTimerRef.current = null;
      }

      const start: TilePoint = [drone.row, drone.col];
      setError(null);
      setPhase('planning');
      setMission({
        droneId: drone.id,
        start,
        goal,
        route: [],
        startedAt: Date.now(),
      });

      try {
        const res = await sendGotoCommand(drone.id, goal, DEFAULT_GNSS_LOSS);
        // Поздний ответ устаревшей миссии — игнорируем.
        if (token !== tokenRef.current) return;

        const route: TilePoint[] = (res.route ?? []).map(([r, c]) => [r, c]);
        setMission((prev) =>
          prev && prev.droneId === drone.id ? { ...prev, route } : prev,
        );
        setPhase('active');
        onFocus(drone.id);

        resetTimerRef.current = setTimeout(() => {
          if (token === tokenRef.current) resetMission();
        }, AUTO_RESET_MS);
      } catch (e) {
        if (token !== tokenRef.current) return;
        setPhase('error');
        setError(e instanceof Error ? e.message : 'Не удалось запустить миссию');
      }
    },
    [onFocus, resetMission],
  );

  return { mission, phase, error, startMission, resetMission };
}
