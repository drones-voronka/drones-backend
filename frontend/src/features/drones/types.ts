import type { Tone } from '@/components/ui/StatusPill';

export type DroneState =
  | 'in-mission'
  | 'warning'
  | 'incident'
  | 'ready';

export interface DroneBadge {
  label: string;
  tone: Tone;
}

export interface DroneRow {
  id: string;
  name: string;
  model: string;
  status: DroneState;
  battery: number;
  lastMission: string;
  /** 0–100 wear percentage. */
  wear: number;
  navigation: DroneBadge;
  /** Plain text or badge for incidents column. */
  incident: DroneBadge | { type: 'text'; value: string };
  gnssLosses: string;
  avgTimeWithoutGnss: string;
  avgError: string;
}

export interface DroneKpi {
  id: string;
  label: string;
  value: string;
  tone: Tone;
  icon: 'total' | 'ready' | 'in-mission' | 'maintenance' | 'unavailable' | 'readiness' | 'navigation';
  /** Optional progress bar (0–100) shown beside the value. */
  progress?: number;
}

export interface ChartPoint {
  label: string;
  value: number;
}

export interface BatteryRange {
  label: string;
  count: number;
}

export interface SensorHealth {
  total: number;
  ok: number;
  warning: number;
  error: number;
}

export interface DroneDetail extends DroneRow {
  currentMission: { id: string; title: string; eta: string };
  telemetry: { altitude: number; speed: number };
  gnss: {
    mode: string;
    terrain: string;
    signalQuality: string;
    navStatus: string;
  };
  incidents: { label: string; time: string }[];
  batteryHistory: ChartPoint[];
  navConfidenceHistory: ChartPoint[];
  components: { label: string; status: string; tone: Tone }[];
  hotspots: { x: number; y: number; tone: Tone }[];
}

export interface DroneDetail extends DroneRow {
  currentMission: { id: string; title: string; eta: string };
  telemetry: { altitude: number; speed: number };
  gnss: {
    mode: string;
    terrain: string;
    signalQuality: string;
    navStatus: string;
  };
  incidents: { label: string; time: string }[];
  batteryHistory: ChartPoint[];
  navConfidenceHistory: ChartPoint[];
  components: { label: string; status: string; tone: Tone }[];
  hotspots: { x: number; y: number; tone: Tone }[];
}
