import { useEffect, useRef } from 'react';
import type { SwarmHeatmap } from '@/features/telemetry';
import styles from './HeatmapInset.module.scss';

interface HeatmapInsetProps {
  heatmap: SwarmHeatmap | null;
}

// Размер канвы отрисовки (CSS отвечает за итоговый масштаб).
const DISPLAY_W = 208;
const DISPLAY_H = 120;

/** Опорные точки рампы хитмапы: синий → зелёный → жёлтый → красный. */
const HEAT_RAMP: { t: number; rgb: [number, number, number] }[] = [
  { t: 0.0, rgb: [13, 27, 62] },
  { t: 0.35, rgb: [25, 140, 120] },
  { t: 0.65, rgb: [230, 200, 60] },
  { t: 1.0, rgb: [241, 92, 99] },
];

/** Цвет рампы по нормированному значению t∈[0,1]. */
function heatColor(t: number): [number, number, number] {
  const x = Math.min(1, Math.max(0, t));
  for (let i = 1; i < HEAT_RAMP.length; i++) {
    if (x <= HEAT_RAMP[i].t) {
      const a = HEAT_RAMP[i - 1];
      const b = HEAT_RAMP[i];
      const k = (x - a.t) / (b.t - a.t || 1);
      return [
        Math.round(a.rgb[0] + (b.rgb[0] - a.rgb[0]) * k),
        Math.round(a.rgb[1] + (b.rgb[1] - a.rgb[1]) * k),
        Math.round(a.rgb[2] + (b.rgb[2] - a.rgb[2]) * k),
      ];
    }
  }
  return HEAT_RAMP[HEAT_RAMP.length - 1].rgb;
}

/** Отрисовка матрицы corr 360×64 с подсветкой пика. */
function drawHeatmap(canvas: HTMLCanvasElement, heatmap: SwarmHeatmap): void {
  const { corr, best } = heatmap;
  const rows = corr.length;
  const cols = rows ? corr[0].length : 0;
  if (!rows || !cols) return;

  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  // Диапазон значений для контраста.
  let min = Infinity;
  let max = -Infinity;
  for (let r = 0; r < rows; r++) {
    const line = corr[r];
    for (let c = 0; c < cols; c++) {
      const v = line[c];
      if (v < min) min = v;
      if (v > max) max = v;
    }
  }
  const span = max - min || 1;

  // Нативная матрица в offscreen, затем масштаб на дисплей.
  const off = document.createElement('canvas');
  off.width = cols;
  off.height = rows;
  const offCtx = off.getContext('2d');
  if (!offCtx) return;

  const img = offCtx.createImageData(cols, rows);
  for (let r = 0; r < rows; r++) {
    const line = corr[r];
    for (let c = 0; c < cols; c++) {
      const [cr, cg, cb] = heatColor((line[c] - min) / span);
      const idx = (r * cols + c) * 4;
      img.data[idx] = cr;
      img.data[idx + 1] = cg;
      img.data[idx + 2] = cb;
      img.data[idx + 3] = 255;
    }
  }
  offCtx.putImageData(img, 0, 0);

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(off, 0, 0, canvas.width, canvas.height);

  // Подсветка ячейки пика рамкой.
  const cellW = canvas.width / cols;
  const cellH = canvas.height / rows;
  const bx = (best.offset / cols) * canvas.width;
  const by = (best.azimuth / rows) * canvas.height;
  ctx.strokeStyle = '#f4f7fa';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(
    bx - 1,
    by - 1,
    Math.max(3, cellW) + 2,
    Math.max(3, cellH) + 2,
  );
}

/**
 * Инсет-панель хитмапы корреляции TRN фокус-борта.
 *
 * Рендерит матрицу corr 360(азимут)×64(смещение) в canvas с рампой
 * синий→зелёный→жёлтый→красный и подсвечивает ячейку пика. Появляется
 * плавно (fade/scale), пока есть хитмапа.
 *
 * @example
 *   const { heatmap } = useSwarmTelemetry();
 *   <HeatmapInset heatmap={heatmap} />
 */
export function HeatmapInset({ heatmap }: HeatmapInsetProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !heatmap) return;
    drawHeatmap(canvas, heatmap);
  }, [heatmap]);

  if (!heatmap) return null;

  return (
    <div className={styles.inset}>
      <p className={styles.head}>TRN · корреляция профиля</p>
      <canvas
        ref={canvasRef}
        className={styles.canvas}
        width={DISPLAY_W}
        height={DISPLAY_H}
      />
      <p className={styles.peak}>
        пик: az {heatmap.best.azimuth}°, corr {heatmap.best.corr.toFixed(2)}
      </p>
    </div>
  );
}
