import { StatusPill } from '@/components/ui/StatusPill';
import { useStand } from '@/features/stand';
import { useMissionDraft } from '../draft';
import styles from './SummaryBar.module.scss';

interface SummaryBarProps {
  current: number;
}

/** Compact running summary of the mission being planned. */
export function SummaryBar({ current }: SummaryBarProps) {
  const { fleet } = useStand();
  const { goalTitle, metrics, droneId } = useMissionDraft();

  const fleetDrone = fleet.find((f) => f.id === droneId);
  const zone = metrics.areaKm2 > 0 ? `${metrics.areaKm2} км²` : 'не задана';
  const drone =
    current >= 3 && fleetDrone
      ? `${fleetDrone.name} ${fleetDrone.model}`
      : 'не выбран';
  const time = metrics.durationMin > 0 ? `≈ ${metrics.durationMin} мин` : '—';

  const items = [
    { label: 'Цель', value: goalTitle },
    { label: 'Зона', value: zone },
    { label: 'Дрон', value: drone },
    { label: 'Время', value: time },
  ];

  return (
    <div className={styles.bar}>
      <div className={styles.items}>
        {items.map((item) => (
          <span key={item.label} className={styles.item}>
            <span className={styles.label}>{item.label}:</span>
            <span className={styles.value}>{item.value}</span>
          </span>
        ))}
      </div>

      <span className={styles.risk}>
        <span className={styles.label}>Риск:</span>
        <StatusPill tone="warning">Средний</StatusPill>
      </span>
    </div>
  );
}
