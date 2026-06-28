import type { Tone } from '@/components/ui/StatusPill';

export type MissionState =
  | 'in-progress'
  | 'warning'
  | 'incident'
  | 'queued'
  | 'completed';

export interface MissionBadge {
  label: string;
  tone: Tone;
}

export interface MissionRow {
  id: string;
  code: string;
  title: string;
  type: string;
  status: MissionState;
  drone: string;
  operator: string;
  /** 0–100, or null when the mission has not started. */
  progress: number | null;
  eta: string;
  navigation: MissionBadge;
  incident: MissionBadge | null;
}

export interface MissionKpi {
  id: string;
  label: string;
  value: string;
  caption: string;
  tone: Tone;
  icon: 'active' | 'done' | 'problem' | 'time' | 'success';
}
