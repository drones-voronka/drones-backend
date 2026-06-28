import type { BatteryRange } from '../../../types';
import styles from './BatteryBarChart.module.scss';

interface BatteryBarChartProps {
  data: BatteryRange[];
}

export function BatteryBarChart({ data }: BatteryBarChartProps) {
  const max = Math.max(...data.map((item) => item.count), 1);

  return (
    <article className={styles.panel}>
      <h3 className={styles.title}>Состояние батарей</h3>
      <div className={styles.chart}>
        <div className={styles.bars}>
          {data.map((item) => (
            <div key={item.label} className={styles.barGroup}>
              <div className={styles.barTrack}>
                <div
                  className={styles.barFill}
                  style={{ height: `${(item.count / max) * 100}%` }}
                />
              </div>
              <span className={styles.barLabel}>{item.label}</span>
            </div>
          ))}
        </div>
      </div>
    </article>
  );
}
