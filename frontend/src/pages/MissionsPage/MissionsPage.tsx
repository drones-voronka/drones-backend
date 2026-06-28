import { MissionsView } from '@/features/missions';
import styles from './MissionsPage.module.scss';

export function MissionsPage() {
  return (
    <div className={styles.page}>
      <MissionsView />
    </div>
  );
}
