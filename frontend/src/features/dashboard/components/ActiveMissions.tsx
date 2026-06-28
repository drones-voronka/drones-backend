import { PlusIcon, MapIcon } from '@/components/icons';
import { StatusPill } from '@/components/ui/StatusPill';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import { MISSION_STATUS } from '../labels';
import styles from './ActiveMissions.module.scss';

const FILL_TONE = {
  normal: styles.fillNormal,
  warning: styles.fillWarning,
  critical: styles.fillCritical,
  info: styles.fillInfo,
  neutral: styles.fillNeutral,
} as const;

export function ActiveMissions() {
  const { missions } = useStand();
  return (
    <section className={styles.card}>
      <header className={styles.head}>
        <h3 className={styles.heading}>Активные миссии</h3>
        <button type="button" className={styles.create}>
          <PlusIcon size={16} />
          Создать миссию
        </button>
      </header>

      <div className={styles.table}>
        <div className={cn(styles.row, styles.headRow)}>
          <span>Миссия</span>
          <span>Статус</span>
          <span>Прогресс</span>
          <span>ETA</span>
          <span>Действия</span>
        </div>

        {missions.length === 0 && (
          <div className={styles.row}>
            <span className={styles.title}>Нет активных миссий</span>
          </div>
        )}
        {missions.map((mission) => {
          const status = MISSION_STATUS[mission.status];
          return (
            <div key={mission.id} className={styles.row}>
              <div className={styles.mission}>
                <span className={styles.code}>{mission.code}</span>
                <span className={styles.title}>{mission.title}</span>
              </div>

              <div>
                <StatusPill tone={status.tone}>{status.label}</StatusPill>
              </div>

              <div className={styles.progressCell}>
                <span className={styles.track}>
                  <span
                    className={cn(styles.fill, FILL_TONE[status.tone])}
                    style={{ width: `${mission.progress}%` }}
                  />
                </span>
                <span className={styles.percent}>{mission.progress}%</span>
              </div>

              <span className={styles.eta}>{mission.eta ?? '—'}</span>

              <div className={styles.actions}>
                <button type="button" className={styles.open}>
                  Открыть
                </button>
                <button type="button" className={styles.mapBtn} aria-label="На карте">
                  <MapIcon size={18} />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
