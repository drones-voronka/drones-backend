import { KpiCards } from '@/features/dashboard/components/KpiCards';
import { OperationalMap } from '@/features/dashboard/components/OperationalMap';
import { IncidentsPanel } from '@/features/dashboard/components/IncidentsPanel';
import { ActiveMissions } from '@/features/dashboard/components/ActiveMissions';
import { FleetHealth } from '@/features/dashboard/components/FleetHealth';
import { ActionLog } from '@/features/dashboard/components/ActionLog';
import styles from './HomePage.module.scss';

export function HomePage() {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <span className={styles.breadcrumb}>Оперативный центр</span>
        <h1 className={styles.title}>Главная</h1>
        <p className={styles.subtitle}>
          Сводка по текущим миссиям и состоянию парка.
        </p>
      </header>

      <KpiCards />

      <div className={styles.split}>
        <OperationalMap />
        <IncidentsPanel />
      </div>

      <div className={styles.split}>
        <ActiveMissions />
        <FleetHealth />
      </div>

      <ActionLog />
    </div>
  );
}
