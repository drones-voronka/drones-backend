import { cn } from '@/utils';
import type { DroneRow } from '../../types';
import { DroneTableRow } from './DroneTableRow';
import styles from './DronesTable.module.scss';

interface DronesTableProps {
  drones: DroneRow[];
  selectedId?: string;
}

export function DronesTable({ drones, selectedId }: DronesTableProps) {
  return (
    <div className={styles.wrap}>
      <div className={styles.table}>
        <div className={cn(styles.row, styles.headRow)}>
          <span>Название</span>
          <span>Модель</span>
          <span>Статус</span>
          <span>Заряд</span>
          <span>Последняя миссия</span>
          <span>Износ</span>
          <span>Нав. надёжность</span>
          <span>Инциденты</span>
          <span>Потери GNSS</span>
          <span>Ср. время без GNSS</span>
          <span>Ср. ошибка</span>
          <span>Действия</span>
        </div>

        {drones.map((drone) => (
          <DroneTableRow
            key={drone.id}
            drone={drone}
            selected={drone.id === selectedId}
          />
        ))}
      </div>
    </div>
  );
}
