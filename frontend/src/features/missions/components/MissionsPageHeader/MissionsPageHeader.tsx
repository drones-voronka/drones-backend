import { Link, useNavigate } from 'react-router-dom';

import {
  ChevronRightIcon,
  DownloadIcon,
  PlusIcon,
} from '@/components/icons';
import { ROUTES } from '@/constants';
import { TOTAL_MISSIONS } from '../../mockData';
import styles from './MissionsPageHeader.module.scss';

export function MissionsPageHeader() {
  const navigate = useNavigate();

  return (
    <header className={styles.header}>
      <div className={styles.heading}>
        <nav className={styles.breadcrumb} aria-label="Breadcrumb">
          <Link className={styles.crumbLink} to={ROUTES.HOME}>
            Оперативный центр
          </Link>
          <ChevronRightIcon size={14} className={styles.crumbSep} />
          <span className={styles.crumbCurrent}>Миссии</span>
        </nav>
        <h1 className={styles.title}>Все миссии</h1>
        <p className={styles.subtitle}>
          Контроль выполнения, навигации и рисков по миссиям.
        </p>
      </div>

      <div className={styles.headerActions}>
        <span className={styles.total}>Всего миссий: {TOTAL_MISSIONS}</span>
        <button type="button" className={styles.secondaryBtn}>
          <DownloadIcon size={16} />
          Экспорт
        </button>
        <button
          type="button"
          className={styles.primaryBtn}
          onClick={() => navigate(ROUTES.MISSION_NEW)}
        >
          <PlusIcon size={16} />
          Новая миссия
        </button>
      </div>
    </header>
  );
}
