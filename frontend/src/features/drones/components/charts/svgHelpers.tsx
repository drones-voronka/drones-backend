/** Shared SVG chart geometry helpers for drone chart panels. */

export const CHART_WIDTH = 318;
export const CHART_HEIGHT = 140;
export const CHART_PAD = { top: 8, right: 8, bottom: 24, left: 28 };

export function chartInnerSize() {
  return {
    width: CHART_WIDTH - CHART_PAD.left - CHART_PAD.right,
    height: CHART_HEIGHT - CHART_PAD.top - CHART_PAD.bottom,
  };
}

/** Map a data value into the chart Y coordinate (higher value = higher on chart). */
export function scaleY(value: number, min: number, max: number, height: number): number {
  if (max === min) return height / 2;
  return height - ((value - min) / (max - min)) * height;
}

/** Build an SVG polyline / area path from normalized points. */
export function linePath(
  points: { x: number; y: number }[],
  closeToBottom = false,
): string {
  if (points.length === 0) return '';

  const line = points
    .map((point, index) => `${index === 0 ? 'M' : 'L'} ${point.x} ${point.y}`)
    .join(' ');

  if (!closeToBottom) return line;

  const last = points[points.length - 1];
  const first = points[0];
  return `${line} L ${last.x} ${CHART_HEIGHT - CHART_PAD.bottom} L ${first.x} ${CHART_HEIGHT - CHART_PAD.bottom} Z`;
}

/** Point on a gauge circle; angle measured clockwise from 12 o'clock. */
export function gaugePoint(cx: number, cy: number, r: number, angle: number) {
  const rad = (angle * Math.PI) / 180;
  return { x: cx + r * Math.sin(rad), y: cy - r * Math.cos(rad) };
}

/** Arc path between two angles on a gauge circle. */
export function gaugeArc(
  cx: number,
  cy: number,
  r: number,
  from: number,
  to: number,
): string {
  const a = gaugePoint(cx, cy, r, from);
  const b = gaugePoint(cx, cy, r, to);
  const large = to - from > 180 ? 1 : 0;
  return `M ${a.x} ${a.y} A ${r} ${r} 0 ${large} 1 ${b.x} ${b.y}`;
}

/** Horizontal grid lines for chart panels. */
export function gridLines(count: number, height: number, left: number, width: number) {
  return Array.from({ length: count }, (_, index) => {
    const y = (index / (count - 1)) * height;
    return (
      <line
        key={index}
        x1={left}
        y1={CHART_PAD.top + y}
        x2={left + width}
        y2={CHART_PAD.top + y}
        stroke="#27313c"
        strokeWidth="0.7"
      />
    );
  });
}
