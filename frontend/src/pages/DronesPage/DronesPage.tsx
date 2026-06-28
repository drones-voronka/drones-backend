import { DronesView } from '@/features/drones';
import styles from './DronesPage.module.scss';

export function DronesPage() {
  return (
    <div className={styles.page}>
      <DronesView />
    </div>
  );
}
