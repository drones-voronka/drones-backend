import type { Tone } from '@/components/ui/StatusPill';

import type { MissionState } from './types';

/** Maps a mission status to its pill label and tone (missions page). */
export const MISSION_STATUS: Record<MissionState, { label: string; tone: Tone }> = {
  queued: { label: 'Ожидает запуска', tone: 'info' },
  completed: { label: 'Завершена', tone: 'neutral' },
  'in-progress': { label: 'Выполняется', tone: 'normal' },
  warning: { label: 'Предупреждение', tone: 'warning' },
  incident: { label: 'Инцидент', tone: 'critical' },
};
