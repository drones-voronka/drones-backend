import { ActivityIcon } from '@/components/icons';
import { StatusPill } from '@/components/ui/StatusPill';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import styles from './ActionLog.module.scss';

export function ActionLog() {
  const { actionLog } = useStand();
  return (
    <section className={styles.card}>
      <header className={styles.head}>
        <ActivityIcon size={18} className={styles.headIcon} />
        <h3 className={styles.heading}>Журнал действий</h3>
      </header>

      <div className={styles.table}>
        <div className={cn(styles.row, styles.headRow)}>
          <span>Время</span>
          <span>Оператор</span>
          <span>Действие</span>
          <span>Объект</span>
          <span>Статус</span>
        </div>

        {actionLog.map((entry) => (
          <div key={entry.id} className={styles.row}>
            <span className={styles.time}>{entry.time}</span>
            <span className={styles.operator}>{entry.operator}</span>
            <span className={styles.action}>{entry.action}</span>
            <span className={styles.target}>{entry.target}</span>
            <div>
              <StatusPill tone={entry.status.tone}>{entry.status.label}</StatusPill>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
