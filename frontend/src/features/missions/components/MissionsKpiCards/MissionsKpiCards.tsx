import type { ReactNode } from 'react';

import {
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  GaugeIcon,
  RocketIcon,
} from '@/components/icons';
import { cn } from '@/utils';
import { MISSION_KPIS } from '../../mockData';
import type { MissionKpi } from '../../types';
import styles from './MissionsKpiCards.module.scss';

const ICONS: Record<MissionKpi['icon'], ReactNode> = {
  active: <RocketIcon size={16} />,
  done: <CheckCircleIcon size={16} />,
  problem: <AlertTriangleIcon size={16} />,
  time: <ClockIcon size={16} />,
  success: <GaugeIcon size={16} />,
};

export function MissionsKpiCards() {
  return (
    <div className={styles.grid}>
      {MISSION_KPIS.map((kpi) => (
        <article key={kpi.id} className={cn(styles.card, styles[kpi.tone])}>
          <header className={styles.head}>
            <span className={styles.label}>{kpi.label}</span>
            <span className={styles.icon}>{ICONS[kpi.icon]}</span>
          </header>

          <span className={styles.value}>{kpi.value}</span>
          <p className={styles.caption}>{kpi.caption}</p>
        </article>
      ))}
    </div>
  );
}
