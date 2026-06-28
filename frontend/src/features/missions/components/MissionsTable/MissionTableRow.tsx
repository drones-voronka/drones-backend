import {
  FileTextIcon,
  MapIcon,
  MoreHorizontalIcon,
} from '@/components/icons';
import { StatusPill, type Tone } from '@/components/ui/StatusPill';
import { cn } from '@/utils';
import { MISSION_STATUS } from '../../labels';
import type { MissionRow } from '../../types';
import styles from './MissionTableRow.module.scss';

const BAR_TONE: Record<Tone, string> = {
  critical: styles.barCritical,
  warning: styles.barWarning,
  info: styles.barInfo,
  normal: styles.barNormal,
  neutral: styles.barNeutral,
};

const FILL_TONE: Record<Tone, string> = {
  normal: styles.fillNormal,
  warning: styles.fillWarning,
  critical: styles.fillCritical,
  info: styles.fillInfo,
  neutral: styles.fillNeutral,
};

interface MissionTableRowProps {
  mission: MissionRow;
}

export function MissionTableRow({ mission }: MissionTableRowProps) {
  const status = MISSION_STATUS[mission.status];
  const progressTone =
    mission.status === 'in-progress' ? 'info' : status.tone;

  return (
    <div className={styles.row}>
      <span className={styles.checkCol}>
        <span className={styles.checkbox} aria-hidden="true" />
      </span>

      <div className={styles.missionCell}>
        <span className={cn(styles.bar, BAR_TONE[status.tone])} />
        <div className={styles.missionText}>
          <span className={styles.code}>{mission.code}</span>
          <span className={styles.title}>{mission.title}</span>
        </div>
      </div>

      <span className={styles.cell}>{mission.type}</span>

      <div>
        <StatusPill tone={status.tone}>{status.label}</StatusPill>
      </div>

      <span className={styles.cell}>{mission.drone}</span>
      <span className={styles.cell}>{mission.operator}</span>

      <div className={styles.progressCell}>
        {mission.progress != null ? (
          <>
            <span className={styles.track}>
              <span
                className={cn(styles.fill, FILL_TONE[progressTone])}
                style={{ width: `${mission.progress}%` }}
              />
            </span>
            <span className={styles.percent}>{mission.progress}%</span>
          </>
        ) : (
          <span className={styles.muted}>—</span>
        )}
      </div>

      <span className={styles.eta}>{mission.eta}</span>

      <div>
        <StatusPill tone={mission.navigation.tone}>
          {mission.navigation.label}
        </StatusPill>
      </div>

      <div>
        {mission.incident ? (
          <StatusPill tone={mission.incident.tone}>
            {mission.incident.label}
          </StatusPill>
        ) : (
          <span className={styles.muted}>—</span>
        )}
      </div>

      <div className={styles.actions}>
        <button type="button" className={styles.open}>
          Открыть
        </button>
        <button type="button" className={styles.iconBtn} aria-label="На карте">
          <MapIcon size={16} />
        </button>
        <button type="button" className={styles.iconBtn} aria-label="Отчёт">
          <FileTextIcon size={16} />
        </button>
        <button type="button" className={styles.iconBtn} aria-label="Ещё">
          <MoreHorizontalIcon size={16} />
        </button>
      </div>
    </div>
  );
}
