import { cn } from '@/utils';
import { ALL_MISSIONS } from '../../mockData';
import { MissionTableRow } from './MissionTableRow';
import styles from './MissionsTable.module.scss';

export function MissionsTable() {
  return (
    <div className={styles.wrap}>
      <div className={styles.table}>
        <div className={cn(styles.row, styles.headRow)}>
          <span className={styles.checkCol}>
            <span className={styles.checkbox} aria-hidden="true" />
          </span>
          <span>Миссия</span>
          <span>Тип</span>
          <span>Статус</span>
          <span>Дрон</span>
          <span>Оператор</span>
          <span>Прогресс</span>
          <span>ETA</span>
          <span>Навигация</span>
          <span>Инциденты</span>
          <span>Действия</span>
        </div>

        {ALL_MISSIONS.map((mission) => (
          <MissionTableRow key={mission.id} mission={mission} />
        ))}
      </div>
    </div>
  );
}
