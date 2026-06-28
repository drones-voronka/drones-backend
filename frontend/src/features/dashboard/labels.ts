import type { Tone } from '@/components/ui/StatusPill';
import type { IncidentPriority, IncidentStatus, MissionStatus } from './types';

/** Maps a mission status to its pill label and tone. */
export const MISSION_STATUS: Record<MissionStatus, { label: string; tone: Tone }> = {
  'in-progress': { label: 'Выполняется', tone: 'normal' },
  warning: { label: 'Предупреждение', tone: 'warning' },
  incident: { label: 'Инцидент', tone: 'critical' },
  queued: { label: 'В очереди', tone: 'neutral' },
  completed: { label: 'Завершена', tone: 'normal' },
};

/** Maps an incident priority to its pill label and tone. */
export const INCIDENT_PRIORITY: Record<
  IncidentPriority,
  { label: string; tone: Tone }
> = {
  critical: { label: 'Критический', tone: 'critical' },
  high: { label: 'Высокий', tone: 'warning' },
  medium: { label: 'Средний', tone: 'warning' },
  low: { label: 'Низкий', tone: 'neutral' },
};

/** Maps an incident status to its pill label and tone. */
export const INCIDENT_STATUS: Record<
  IncidentStatus,
  { label: string; tone: Tone }
> = {
  open: { label: 'Открыт', tone: 'critical' },
  'in-progress': { label: 'В работе', tone: 'info' },
  resolved: { label: 'Устранён', tone: 'normal' },
};
