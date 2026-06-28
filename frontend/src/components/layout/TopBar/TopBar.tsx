import { Link, useNavigate } from 'react-router-dom';

import { EagleMark, SearchIcon, PlusIcon, BellIcon, ChevronDownIcon } from '@/components/icons';
import { APP_BRAND, ROUTES } from '@/constants';
import styles from './TopBar.module.scss';

/** Global application top bar: brand, search, primary action and account. */
export function TopBar() {
  const navigate = useNavigate();

  return (
    <header className={styles.bar}>
      <Link to={ROUTES.HOME} className={styles.brand} aria-label={APP_BRAND}>
        <span className={styles.mark}>
          <EagleMark size={20} />
        </span>
        <span className={styles.wordmark}>{APP_BRAND}</span>
      </Link>

      <div className={styles.search}>
        <SearchIcon size={16} />
        <input
          className={styles.searchInput}
          type="search"
          placeholder="Поиск миссий, дронов, операторов, объектов"
          aria-label="Поиск"
        />
      </div>

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.newMission}
          onClick={() => navigate(ROUTES.MISSION_NEW)}
        >
          <PlusIcon size={16} />
          Новая миссия
        </button>

        <button type="button" className={styles.bell} aria-label="Уведомления">
          <BellIcon size={20} />
          <span className={styles.bellBadge}>3</span>
        </button>

        <button type="button" className={styles.org}>
          <span className={styles.orgDot} />
          Логистика‑Север
        </button>

        <button type="button" className={styles.user}>
          <span className={styles.avatar}>ИС</span>
          <span className={styles.userMeta}>
            <span className={styles.userName}>Игорь Соколов</span>
            <span className={styles.userRole}>Оператор</span>
          </span>
          <ChevronDownIcon size={14} className={styles.userChevron} />
        </button>
      </div>
    </header>
  );
}
