import {
  BATTERY_RANGES,
  NAVIGATION_RELIABILITY,
  SENSOR_HEALTH,
  TECHNICAL_CONDITION,
} from '../../mockData';
import { LineChartPanel } from '../charts/LineChartPanel';
import { BatteryBarChart } from './charts/BatteryBarChart';
import { SensorGaugeChart } from './charts/SensorGaugeChart';
import styles from './DronesAnalytics.module.scss';

export function DronesAnalytics() {
  return (
    <div className={styles.grid}>
      <LineChartPanel
        title="Техническое состояние"
        data={TECHNICAL_CONDITION}
        yMin={0}
        yMax={100}
        yTicks={[0, 24, 47, 71, 94]}
      />
      <BatteryBarChart data={BATTERY_RANGES} />
      <SensorGaugeChart data={SENSOR_HEALTH} />
      <LineChartPanel
        title="Навигационная надёжность"
        data={NAVIGATION_RELIABILITY}
        yMin={0}
        yMax={100}
        yTicks={[0, 24, 48, 71, 95]}
      />
    </div>
  );
}
