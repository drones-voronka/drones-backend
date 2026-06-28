import type { TilePoint } from '@/features/telemetry';

/** Путевая точка маршрута в координатах тайла. */
export interface Waypoint {
  row: number;
  col: number;
}

/** Окно потери GNSS относительно момента команды (секунды). */
export interface GnssLossWindow {
  from_s: number;
  to_s: number;
}

/** Тело команды «лететь в точку» с окном потери GNSS. */
export interface GotoCommand {
  type: 'goto';
  waypoints: Waypoint[];
  gnss_loss: GnssLossWindow;
}

/** Ответ на команду: оптимальный A*-маршрут в координатах тайла. */
export interface GotoResponse {
  status: string;
  drone_id: string;
  /** Маршрут A* — массив [row, col]. */
  route: [number, number][];
}

/** Окно потери GNSS по умолчанию для демо-миссии. */
export const DEFAULT_GNSS_LOSS: GnssLossWindow = { from_s: 3, to_s: 60 };

/** Базовый адрес API без хвостового слэша. */
function apiBase(): string {
  const base = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  return base.replace(/\/+$/, '');
}

/**
 * Отправка команды goto: борт строит A*-маршрут до цели и теряет GNSS в окне.
 *
 * @example
 *   const res = await sendGotoCommand('uav-3', [40, 200]);
 *   console.log(res.route); // [[r, c], ...]
 */
export async function sendGotoCommand(
  droneId: string,
  goal: TilePoint,
  gnssLoss: GnssLossWindow = DEFAULT_GNSS_LOSS,
): Promise<GotoResponse> {
  const body: GotoCommand = {
    type: 'goto',
    waypoints: [{ row: goal[0], col: goal[1] }],
    gnss_loss: gnssLoss,
  };

  const res = await fetch(
    `${apiBase()}/simulation/flights/${droneId}/command`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
  );

  if (!res.ok) {
    throw new Error(`Команда миссии отклонена (${res.status})`);
  }

  return (await res.json()) as GotoResponse;
}
