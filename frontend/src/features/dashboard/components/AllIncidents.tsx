import { Link } from 'react-router-dom';

import {
  ArrowDownIcon,
  ArrowUpDownIcon,
  BellIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  DownloadIcon,
  MapIcon,
  MoreHorizontalIcon,
  RotateCcwIcon,
  SearchIcon,
} from '@/components/icons';
import { StatusPill, type Tone } from '@/components/ui/StatusPill';
import { ROUTES } from '@/constants';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import { INCIDENT_PRIORITY, INCIDENT_STATUS } from '../labels';
import styles from './AllIncidents.module.scss';

const BAR_TONE: Record<Tone, string> = {
  critical: styles.barCritical,
  warning: styles.barWarning,
  info: styles.barInfo,
  normal: styles.barNormal,
  neutral: styles.barNeutral,
};

const FILTERS = [
  'Приоритет',
  'Статус',
  'Тип',
  'Миссия',
  'Дрон',
  'Оператор',
  'Период',
  'Навигация',
];

/** Full-width incidents list — the "Все инциденты" page. */
export function AllIncidents() {
  const { allIncidents } = useStand();
  return (
    <section className={styles.root}>
      <header className={styles.header}>
        <div className={styles.heading}>
          <nav className={styles.breadcrumb} aria-label="Breadcrumb">
            <Link className={styles.crumbLink} to={ROUTES.HOME}>
              Оперативный центр
            </Link>
            <ChevronRightIcon size={14} className={styles.crumbSep} />
            <span className={styles.crumbCurrent}>Инциденты</span>
          </nav>
          <h1 className={styles.title}>Все инциденты</h1>
          <p className={styles.subtitle}>
            Контроль рисков, событий и отклонений по миссиям и аппаратам.
          </p>
        </div>

        <div className={styles.headerActions}>
          <button type="button" className={styles.secondaryBtn}>
            <DownloadIcon size={16} />
            Экспорт
          </button>
          <button type="button" className={styles.secondaryBtn}>
            <BellIcon size={16} />
            Настроить уведомления
          </button>
        </div>
      </header>

      <div className={styles.filters}>
        <div className={styles.filtersRow}>
          <label className={styles.search}>
            <SearchIcon size={16} className={styles.searchIcon} />
            <input
              type="text"
              className={styles.searchInput}
              placeholder="Поиск инцидентов"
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
          <span className={styles.total}>всего {allIncidents.length}</span>
          <button type="button" className={styles.reset}>
            <RotateCcwIcon size={16} />
            Сбросить
          </button>
        </div>
      </div>

      <div className={styles.table}>
        <div className={cn(styles.row, styles.headRow)}>
          <span className={styles.checkCol}>
            <span className={styles.checkbox} aria-hidden="true" />
          </span>
          <span className={styles.headColSortable}>
            Инцидент
            <ArrowUpDownIcon size={14} className={styles.sortIcon} />
          </span>
          <span className={styles.headColUppercase}>Приоритет</span>
          <span className={styles.headColUppercase}>Статус</span>
          <span className={styles.headColUppercase}>Миссия</span>
          <span className={styles.headColUppercase}>Дрон</span>
          <span className={styles.headColSortable}>
            Время
            <ArrowDownIcon size={14} className={styles.sortIcon} />
          </span>
          <span className={styles.headColUppercase}>Навигация</span>
          <span className={styles.headColUppercase}>Ответственный</span>
          <span className={styles.headColUppercase}>Действия</span>
        </div>

        {allIncidents.length === 0 && (
          <div className={styles.row}>
            <span className={styles.incidentTitle}>
              Активных инцидентов нет — парк в норме.
            </span>
          </div>
        )}
        {allIncidents.map((incident) => {
          const priority = INCIDENT_PRIORITY[incident.priority];
          const status = INCIDENT_STATUS[incident.status];
          return (
            <div key={incident.id} className={styles.row}>
              <span className={styles.checkCol}>
                <span className={styles.checkbox} aria-hidden="true" />
              </span>

              <div className={styles.incidentCell}>
                <span className={cn(styles.bar, BAR_TONE[priority.tone])} />
                <span className={styles.incidentTitle}>{incident.title}</span>
              </div>

              <div>
                <StatusPill tone={priority.tone} compact>
                  {priority.label}
                </StatusPill>
              </div>

              <div>
                <StatusPill tone={status.tone} compact>
                  {status.label}
                </StatusPill>
              </div>

              <span className={styles.mission}>{incident.mission}</span>
              <span className={styles.drone}>{incident.drone}</span>
              <span className={styles.time}>{incident.time}</span>
              <span className={styles.navigation}>{incident.navigation}</span>
              <span className={styles.responsible}>{incident.responsible}</span>

              <div className={styles.actions}>
                <button type="button" className={styles.openBtn}>
                  Открыть
                </button>
                <button
                  type="button"
                  className={styles.iconBtn}
                  aria-label="На карте"
                >
                  <MapIcon size={16} />
                </button>
                <button
                  type="button"
                  className={styles.iconBtn}
                  aria-label="Ещё"
                >
                  <MoreHorizontalIcon size={16} />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
