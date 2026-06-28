import { cn } from '@/utils';

import type { ChartPoint } from '../../types';
import {
  CHART_HEIGHT,
  CHART_PAD,
  CHART_WIDTH,
  chartInnerSize,
  gridLines,
  linePath,
  scaleY,
} from './svgHelpers';
import styles from './LineChartPanel.module.scss';

export type LineChartVariant = 'primary' | 'success';

interface LineChartPanelProps {
  title: string;
  data: ChartPoint[];
  yMin?: number;
  yMax?: number;
  yTicks?: number[];
  variant?: LineChartVariant;
  compact?: boolean;
  className?: string;
}

export function LineChartPanel({
  title,
  data,
  yMin,
  yMax,
  yTicks,
  variant = 'primary',
  compact = false,
  className,
}: LineChartPanelProps) {
  const { width, height } = chartInnerSize();
  const values = data.map((point) => point.value);
  const min = yMin ?? Math.min(...values, 0);
  const max = yMax ?? Math.max(...values);
  const ticks = yTicks ?? [min, min + (max - min) * 0.25, min + (max - min) * 0.5, min + (max - min) * 0.75, max];

  const points = data.map((point, index) => ({
    x: CHART_PAD.left + (index / Math.max(data.length - 1, 1)) * width,
    y: CHART_PAD.top + scaleY(point.value, min, max, height),
  }));

  const areaPath = linePath(points, true);
  const strokePath = linePath(points);

  return (
    <article className={cn(styles.panel, styles[variant], compact && styles.compact, className)}>
      <h3 className={styles.title}>{title}</h3>
      <svg
        viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`}
        className={styles.chart}
        aria-hidden="true"
      >
        {gridLines(5, height, CHART_PAD.left, width)}
        {ticks.map((tick) => (
          <text
            key={tick}
            x={CHART_PAD.left - 6}
            y={CHART_PAD.top + scaleY(tick, min, max, height) + 3}
            className={styles.axisLabel}
            textAnchor="end"
          >
            {Math.round(tick)}
          </text>
        ))}
        <path d={areaPath} className={styles.area} />
        <path d={strokePath} className={styles.line} fill="none" />
        {points.map((point, index) => (
          <circle
            key={data[index].label}
            cx={point.x}
            cy={point.y}
            r={3}
            className={styles.dot}
          />
        ))}
        {data.map((point, index) => (
          <text
            key={point.label}
            x={CHART_PAD.left + (index / Math.max(data.length - 1, 1)) * width}
            y={CHART_HEIGHT - 6}
            className={styles.axisLabel}
            textAnchor="middle"
          >
            {point.label}
          </text>
        ))}
      </svg>
    </article>
  );
}
