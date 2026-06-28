import type { Tone } from '@/components/ui/StatusPill';

import type { DroneState } from './types';

/** Maps a drone status to its pill label and tone (drones page). */
export const DRONE_STATUS: Record<DroneState, { label: string; tone: Tone }> = {
  ready: { label: 'Готов к вылету', tone: 'info' },
  'in-mission': { label: 'В миссии', tone: 'normal' },
  warning: { label: 'Предупреждение', tone: 'warning' },
  incident: { label: 'Инцидент', tone: 'critical' },
};

/** Wear progress bar tone by percentage threshold. */
export function wearTone(wear: number): Tone {
  if (wear >= 25) return 'warning';
  return 'info';
}

/** Battery text color class key by charge level. */
export function batteryTone(charge: number): 'high' | 'medium' | 'low' {
  if (charge > 50) return 'high';
  if (charge >= 20) return 'medium';
  return 'low';
}
