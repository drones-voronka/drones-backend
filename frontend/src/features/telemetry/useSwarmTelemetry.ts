import { useCallback, useEffect, useRef, useState } from 'react';

/** Источник навигационного решения борта. */
export type DroneSource = 'GNSS' | 'TRN';

/** Состояние борта для UI (по источнику навигации). */
export type DroneStatus = 'flying' | 'warning';

/** Точка в координатах тайла: [row, col] в пикселях (0..size), row растёт вниз. */
export type TilePoint = [number, number];

/** Живое состояние одного борта на текущий кадр (в координатах тайла). */
export interface LiveDrone {
  id: string;
  /** Группа/оператор (op-iidea-1 | op-iidea-2 | op-iidea-3) — поле g кадра. */
  group: string;
  src: DroneSource;
  /** Уверенность оценки, 0..1. */
  conf: number;
  /** Ошибка оценки в метрах. */
  err: number;
  /** Текущая строка оценки est (пиксель тайла). */
  row: number;
  /** Текущий столбец оценки est (пиксель тайла). */
  col: number;
  /** Текущая строка эталона truth. */
  truthRow: number;
  /** Текущий столбец эталона truth. */
  truthCol: number;
  status: DroneStatus;
  /** След оценки est: [row, col][]. */
  estTrail: TilePoint[];
  /** След эталона truth: [row, col][]. */
  truthTrail: TilePoint[];
}

/** Пик корреляции профиля TRN (лучшая ячейка хитмапы). */
export interface HeatmapPeak {
  azimuth: number;
  offset: number;
  corr: number;
}

/** Хитмапа корреляции TRN текущего фокус-борта. */
export interface SwarmHeatmap {
  /** Борт, к которому относится хитмапа. */
  droneId: string;
  /** Матрица корреляции 360(азимут)×64(смещение), значения ~[0..1]. */
  corr: number[][];
  /** Лучшая ячейка матрицы. */
  best: HeatmapPeak;
  /** Ось азимутов 0..359. */
  azimuths: number[];
  /** Ось смещений 0..63. */
  offsets: number[];
}

/** Результат хука телеметрии роя. */
export interface SwarmTelemetry {
  /** Живое состояние всех бортов на текущий кадр (в координатах тайла). */
  drones: LiveDrone[];
  /** Открыт ли WS прямо сейчас. */
  connected: boolean;
  /** Хитмапа TRN текущего фокус-борта (null, если фокуса/данных нет). */
  heatmap: SwarmHeatmap | null;
  /** Задаёт фокус-борт: шлёт {"focus":id} в общий сокет; null снимает фокус. */
  setFocus: (id: string | null) => void;
}

/** Сырой борт из WS-кадра. */
interface SwarmDroneFrame {
  id: string;
  g: string;
  truth: [number, number];
  est: [number, number];
  src: DroneSource;
  conf: number;
  err: number;
}

/** Сырая хитмапа из поля focus кадра. */
interface HeatmapFrame {
  type: string;
  aircraft_id: string;
  ts: number;
  azimuths: number[];
  offsets: number[];
  corr: number[][];
  best: HeatmapPeak;
}

/** Сырой кадр роя из WS. */
interface SwarmFrame {
  type: string;
  ts: number;
  drones: SwarmDroneFrame[];
  /** Хитмапа фокус-борта (приходит только при активном focus). */
  focus?: { id: string; heatmap: HeatmapFrame };
}

/** Накопленный след одного борта в координатах тайла. */
interface DroneTrail {
  group: string;
  est: TilePoint[];
  truth: TilePoint[];
  src: DroneSource;
  conf: number;
  err: number;
  row: number;
  col: number;
  truthRow: number;
  truthCol: number;
}

/** Максимум точек в одном следе. */
const TRAIL_CAP = 150;
/** Задержка переподключения WS, мс. */
const RECONNECT_DELAY = 2000;

/** Вывод WS-URL из базового HTTP-адреса API. */
function resolveSwarmWsUrl(): string {
  const base = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  // Берём только origin (отбрасываем путь вроде /api), затем http→ws / https→wss.
  const url = new URL(base);
  const proto = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${url.host}/simulation/swarm/ws`;
}

/** Добавляет точку в след с ограничением длины. */
function pushCapped(trail: TilePoint[], point: TilePoint): void {
  trail.push(point);
  if (trail.length > TRAIL_CAP) trail.shift();
}

/**
 * Подписка на живую телеметрию роя по WebSocket.
 *
 * Открывает один общий сокет, переподключается при разрыве, копит следы
 * est/truth по каждому борту прямо в координатах тайла [row, col] (без гео-
 * конвертации) и отдаёт живое состояние бортов и флаг подключения. Через
 * setFocus тем же сокетом запрашивается хитмапа TRN выбранного борта; она
 * приходит в поле focus кадра и отдаётся в heatmap. Битые кадры пропускаются.
 *
 * @example
 *   const { drones, connected, heatmap, setFocus } = useSwarmTelemetry();
 *   const sector = drones.filter((d) => d.group === 'op-iidea-1');
 *   setFocus('uav-3');
 */
export function useSwarmTelemetry(): SwarmTelemetry {
  const [state, setState] = useState<{
    drones: LiveDrone[];
    connected: boolean;
    heatmap: SwarmHeatmap | null;
  }>({
    drones: [],
    connected: false,
    heatmap: null,
  });

  // Следы переживают перерисовки; в state кладём только снимок на кадр.
  const trailsRef = useRef<Map<string, DroneTrail>>(new Map());
  // Текущий сокет — переиспользуем для отправки focus.
  const socketRef = useRef<WebSocket | null>(null);
  // Текущий фокус-борт — переотправляем при reconnect.
  const focusRef = useRef<string | null>(null);

  // Установка фокуса
  const setFocus = useCallback((id: string | null) => {
    focusRef.current = id;
    // Сменили фокус — старая хитмапа неактуальна.
    setState((prev) => ({ ...prev, heatmap: null }));
    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ focus: id }));
    }
  }, []);

  useEffect(() => {
    const wsUrl = resolveSwarmWsUrl();
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let disposed = false;

    const handleFrame = (frame: SwarmFrame) => {
      if (frame.type !== 'swarm' || !Array.isArray(frame.drones)) return;
      const trails = trailsRef.current;

      for (const d of frame.drones) {
        const estPoint: TilePoint = [d.est[0], d.est[1]];
        const truthPoint: TilePoint = [d.truth[0], d.truth[1]];

        let trail = trails.get(d.id);
        if (!trail) {
          trail = {
            group: d.g,
            est: [],
            truth: [],
            src: d.src,
            conf: d.conf,
            err: d.err,
            row: estPoint[0],
            col: estPoint[1],
            truthRow: truthPoint[0],
            truthCol: truthPoint[1],
          };
          trails.set(d.id, trail);
        }

        pushCapped(trail.est, estPoint);
        pushCapped(trail.truth, truthPoint);

        trail.group = d.g;
        trail.src = d.src;
        trail.conf = d.conf;
        trail.err = d.err;
        trail.row = estPoint[0];
        trail.col = estPoint[1];
        trail.truthRow = truthPoint[0];
        trail.truthCol = truthPoint[1];
      }

      const drones: LiveDrone[] = [];
      for (const [id, trail] of trails) {
        drones.push({
          id,
          group: trail.group,
          src: trail.src,
          conf: trail.conf,
          err: trail.err,
          row: trail.row,
          col: trail.col,
          truthRow: trail.truthRow,
          truthCol: trail.truthCol,
          status: trail.src === 'TRN' ? 'warning' : 'flying',
          estTrail: trail.est.slice(),
          truthTrail: trail.truth.slice(),
        });
      }

      // Хитмапа — только для текущего фокус-борта.
      let nextHeatmap: SwarmHeatmap | null | undefined;
      const focus = frame.focus;
      if (focus && focus.id === focusRef.current) {
        const h = focus.heatmap;
        if (h && Array.isArray(h.corr) && h.best) {
          nextHeatmap = {
            droneId: focus.id,
            corr: h.corr,
            best: h.best,
            azimuths: h.azimuths ?? [],
            offsets: h.offsets ?? [],
          };
        }
      }

      setState((prev) => ({
        drones,
        connected: true,
        heatmap: nextHeatmap !== undefined ? nextHeatmap : prev.heatmap,
      }));
    };

    const connect = () => {
      if (disposed) return;
      const socket = new WebSocket(wsUrl);
      socketRef.current = socket;

      socket.onopen = () => {
        if (disposed) return;
        setState((prev) => ({ ...prev, connected: true }));
        // Переотправляем активный фокус после переподключения.
        if (focusRef.current && socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ focus: focusRef.current }));
        }
      };

      socket.onmessage = (event) => {
        try {
          const frame = JSON.parse(event.data as string) as SwarmFrame;
          handleFrame(frame);
        } catch {
          // Битый кадр — пропускаем, UI не роняем.
        }
      };

      socket.onclose = () => {
        if (disposed) return;
        setState((prev) => ({ ...prev, connected: false }));
        reconnectTimer = setTimeout(connect, RECONNECT_DELAY);
      };

      socket.onerror = () => {
        // Закрытие обработает onclose → переподключение.
        socket.close();
      };
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      const socket = socketRef.current;
      if (socket) {
        socket.onclose = null;
        socket.close();
      }
      socketRef.current = null;
    };
  }, []);

  return {
    drones: state.drones,
    connected: state.connected,
    heatmap: state.heatmap,
    setFocus,
  };
}
