import { MissionsFilters } from './MissionsFilters/MissionsFilters';
import { MissionsKpiCards } from './MissionsKpiCards/MissionsKpiCards';
import { MissionsPageHeader } from './MissionsPageHeader/MissionsPageHeader';
import { MissionsTable } from './MissionsTable/MissionsTable';
import styles from './MissionsView.module.scss';

export function MissionsView() {
  return (
    <section className={styles.root}>
      <MissionsPageHeader />
      <MissionsKpiCards />
      <MissionsFilters />
      <MissionsTable />
    </section>
  );
}
