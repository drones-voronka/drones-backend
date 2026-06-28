import { useNavigate } from 'react-router-dom';

import { BatteryIcon, MoreHorizontalIcon } from '@/components/icons';
import { ProgressBar } from '@/components/ui/ProgressBar';
import { StatusPill } from '@/components/ui/StatusPill';
import { buildDroneDetailsPath } from '@/constants';
import { cn } from '@/utils';
import { batteryTone, DRONE_STATUS, wearTone } from '../../labels';
import type { DroneRow } from '../../types';
import styles from './DroneTableRow.module.scss';

const BATTERY_CLASS = {
  high: styles.batteryHigh,
  medium: styles.batteryMedium,
  low: styles.batteryLow,
} as const;

interface DroneTableRowProps {
  drone: DroneRow;
  selected?: boolean;
}

export function DroneTableRow({ drone, selected = false }: DroneTableRowProps) {
  const navigate = useNavigate();
  const status = DRONE_STATUS[drone.status];
  const batteryClass = BATTERY_CLASS[batteryTone(drone.battery)];

  const openDetail = () => {
    navigate(buildDroneDetailsPath(drone.id));
  };

  return (
    <div
      className={cn(styles.row, selected && styles.selected)}
      onClick={openDetail}
      role="button"
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          openDetail();
        }
      }}
    >
      <span className={styles.name}>{drone.name}</span>
      <span className={styles.cell}>{drone.model}</span>

      <div>
        <StatusPill tone={status.tone}>{status.label}</StatusPill>
      </div>

      <div className={styles.battery}>
        <BatteryIcon size={16} className={styles.batteryIcon} />
        <span className={cn(styles.batteryValue, batteryClass)}>{drone.battery}%</span>
      </div>

      <span className={styles.mission}>{drone.lastMission}</span>

      <div className={styles.wear}>
        <ProgressBar value={drone.wear} tone={wearTone(drone.wear)} className={styles.wearBar} />
        <span className={styles.wearValue}>{drone.wear}%</span>
      </div>

      <div>
        <StatusPill tone={drone.navigation.tone}>{drone.navigation.label}</StatusPill>
      </div>

      <div>
        {'label' in drone.incident ? (
          <StatusPill tone={drone.incident.tone}>{drone.incident.label}</StatusPill>
        ) : (
          <span className={styles.muted}>{drone.incident.value}</span>
        )}
      </div>

      <span className={styles.mono}>{drone.gnssLosses}</span>
      <span className={styles.mono}>{drone.avgTimeWithoutGnss}</span>
      <span className={styles.mono}>{drone.avgError}</span>

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.open}
          onClick={(event) => {
            event.stopPropagation();
            openDetail();
          }}
        >
          Открыть
        </button>
        <button
          type="button"
          className={styles.iconBtn}
          aria-label="Ещё"
          onClick={(event) => event.stopPropagation()}
        >
          <MoreHorizontalIcon size={16} />
        </button>
      </div>
    </div>
  );
}
