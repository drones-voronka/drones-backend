import {
  BookmarkIcon,
  ChevronDownIcon,
  RotateCcwIcon,
  SearchIcon,
} from '@/components/icons';
import { TOTAL_MISSIONS } from '../../mockData';
import styles from './MissionsFilters.module.scss';

const FILTERS = [
  'Статус',
  'Тип миссии',
  'Регион',
  'Дрон',
  'Оператор',
  'Период',
];

export function MissionsFilters() {
  return (
    <div className={styles.filters}>
      <div className={styles.filtersRow}>
        <label className={styles.search}>
          <SearchIcon size={16} className={styles.searchIcon} />
          <input
            type="text"
            className={styles.searchInput}
            placeholder="Поиск по миссии, дрону, оператору или объекту"
          />
        </label>

        {FILTERS.map((filter) => (
          <button key={filter} type="button" className={styles.chip}>
            <span className={styles.chipLabel}>{filter}:</span>
            <span className={styles.chipValue}>Все</span>
            <ChevronDownIcon size={14} className={styles.chipChevron} />
          </button>
        ))}
      </div>

      <div className={styles.filtersFoot}>
        <span className={styles.total}>всего {TOTAL_MISSIONS}</span>
        <div className={styles.footActions}>
          <button type="button" className={styles.reset}>
            <RotateCcwIcon size={16} />
            Сбросить
          </button>
          <button type="button" className={styles.save}>
            <BookmarkIcon size={16} />
            Сохранить представление
          </button>
        </div>
      </div>
    </div>
  );
}
