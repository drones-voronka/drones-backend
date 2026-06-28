/** Semantic severity / status tone reused across the dashboard. */
export type Severity = 'normal' | 'warning' | 'critical' | 'info';

export type Trend = 'up' | 'down' | 'flat';

export interface KpiStat {
  id: string;
  label: string;
  value: string;
  caption: string;
  /** Inline link rendered under the caption. */
  action: { label: string; to: string };
  tone: Severity;
  icon: 'mission' | 'drone' | 'signal-lost' | 'navigation';
  /** Optional 0–100 progress shown as a bar (e.g. navigation confidence). */
  progress?: number;
}

export type MissionStatus =
  | 'in-progress'
  | 'warning'
  | 'incident'
  | 'queued'
  | 'completed';

export interface Mission {
  id: string;
  code: string;
  title: string;
  type: string;
  status: MissionStatus;
  progress: number;
  eta: string | null;
  drone?: string;
  operator?: string;
  navigation?: { label: string; tone: Severity };
  incident?: { label: string; tone: Severity } | null;
}

export interface Incident {
  id: string;
  code: string;
  title: string;
  meta: string;
  severity: Severity;
  /** Secondary action label varies per incident (e.g. "На карте" / "Трансляция"). */
  secondaryAction: string;
}

export type IncidentPriority = 'critical' | 'high' | 'medium' | 'low';

export type IncidentStatus = 'open' | 'in-progress' | 'resolved';

/** Row shape for the expanded "Все инциденты" table. */
export interface IncidentRow {
  id: string;
  title: string;
  priority: IncidentPriority;
  status: IncidentStatus;
  mission: string;
  drone: string;
  time: string;
  navigation: string;
  responsible: string;
}

export interface ActionLogEntry {
  id: string;
  time: string;
  operator: string;
  action: string;
  target: string;
  status: { label: string; tone: Severity };
}

export interface DroneTelemetry {
  id: string;
  name: string;
  missionTitle: string;
  state: { label: string; tone: Severity };
  eta: string;
  battery: number;
  altitude: number;
  speed: number;
  link: string;
  navigation: string;
  confidence: number;
  /** Extra warning shown in the fullscreen card (e.g. GNSS state). */
  alert?: { label: string; tone: Severity };
}

export interface FleetHealth {
  total: number;
  ready: number;
  maintenance: number;
  inactive: number;
  averageCharge: number;
}
