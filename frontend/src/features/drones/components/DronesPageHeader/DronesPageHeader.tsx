import { Link } from 'react-router-dom';

import {
  ChevronRightIcon,
  ClockIcon,
  DownloadIcon,
  PlusIcon,
} from '@/components/icons';
import { ROUTES } from '@/constants';
import styles from './DronesPageHeader.module.scss';

export function DronesPageHeader() {
  return (
    <header className={styles.header}>
      <div className={styles.heading}>
        <nav className={styles.breadcrumb} aria-label="Breadcrumb">
          <Link className={styles.crumbLink} to={ROUTES.HOME}>
            Оперативный центр
          </Link>
          <ChevronRightIcon size={14} className={styles.crumbSep} />
          <span className={styles.crumbCurrent}>Парк дронов</span>
        </nav>
        <h1 className={styles.title}>Парк дронов</h1>
        <p className={styles.subtitle}>
          Техническое и навигационное состояние всех аппаратов.
        </p>
      </div>

      <div className={styles.headerActions}>
        <button type="button" className={styles.primaryBtn}>
          <PlusIcon size={16} />
          Добавить аппарат
        </button>
        <button type="button" className={styles.secondaryBtn}>
          <ClockIcon size={16} />
          История эксплуатации
        </button>
        <button type="button" className={styles.secondaryBtn}>
          <DownloadIcon size={16} />
          Экспорт
        </button>
      </div>
    </header>
  );
}
