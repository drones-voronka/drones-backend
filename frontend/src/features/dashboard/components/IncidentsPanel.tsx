import { useNavigate } from 'react-router-dom';

import { ROUTES } from '@/constants';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import type { Severity } from '../types';
import styles from './IncidentsPanel.module.scss';

const BAR_TONE: Record<Severity, string> = {
  critical: styles.barCritical,
  warning: styles.barWarning,
  info: styles.barInfo,
  normal: styles.barNormal,
};

export function IncidentsPanel() {
  const navigate = useNavigate();
  const { incidents } = useStand();

  return (
    <section className={styles.panel}>
      <header className={styles.head}>
        <div className={styles.title}>
          <h3 className={styles.heading}>Инциденты</h3>
          <span className={styles.count}>{incidents.length}</span>
        </div>
        <button
          type="button"
          className={styles.all}
          onClick={() => navigate(ROUTES.INCIDENTS)}
        >
          Все инциденты
        </button>
      </header>

      <div className={styles.list}>
        {incidents.length === 0 && (
          <p className={styles.meta}>Активных инцидентов нет — парк в норме.</p>
        )}
        {incidents.map((incident) => (
          <article key={incident.id} className={styles.item}>
            <span className={cn(styles.bar, BAR_TONE[incident.severity])} />
            <div className={styles.body}>
              <p className={styles.itemTitle}>
                {incident.code} · {incident.title}
              </p>
              <p className={styles.meta}>{incident.meta}</p>
              <div className={styles.itemActions}>
                <button type="button" className={styles.action}>
                  Открыть миссию
                </button>
                <button type="button" className={styles.action}>
                  {incident.secondaryAction}
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
