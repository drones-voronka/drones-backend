import { useStand } from '@/features/stand';
import { LineChartPanel } from '../charts/LineChartPanel';
import { BatteryBarChart } from './charts/BatteryBarChart';
import { SensorGaugeChart } from './charts/SensorGaugeChart';
import styles from './DronesAnalytics.module.scss';

export function DronesAnalytics() {
  const { analytics } = useStand();

  return (
    <div className={styles.grid}>
      <LineChartPanel
        title="Техническое состояние"
        data={analytics.techSeries}
        yMin={0}
        yMax={100}
        yTicks={[0, 24, 47, 71, 94]}
      />
      <BatteryBarChart data={analytics.batteryRanges} />
      <SensorGaugeChart data={analytics.sensorHealth} />
      <LineChartPanel
        title="Навигационная надёжность"
        data={analytics.navSeries}
        yMin={0}
        yMax={100}
        yTicks={[0, 24, 48, 71, 95]}
      />
    </div>
  );
}
