import { Outlet } from 'react-router-dom';

import { TopBar } from '@/components/layout/TopBar';
import { StandProvider } from '@/features/stand';
import styles from './Layout.module.scss';

export function Layout() {
  return (
    <StandProvider>
      <div className={styles.layout}>
        <TopBar />
        <main className={styles.main}>
          <Outlet />
        </main>
      </div>
    </StandProvider>
  );
}
