import { AllIncidents } from '@/features/dashboard/components/AllIncidents';
import styles from './IncidentsPage.module.scss';

export function IncidentsPage() {
  return (
    <div className={styles.page}>
      <AllIncidents />
    </div>
  );
}
