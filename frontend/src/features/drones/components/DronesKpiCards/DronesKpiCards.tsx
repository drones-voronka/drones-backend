import type { ReactNode } from 'react';

import {
  CircleOffIcon,
  GaugeIcon,
  NavigationIcon,
  PlaneIcon,
  SendIcon,
  ShieldIcon,
  WrenchIcon,
} from '@/components/icons';
import { ProgressBar } from '@/components/ui/ProgressBar';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import type { DroneKpi } from '../../types';
import styles from './DronesKpiCards.module.scss';

const ICONS: Record<DroneKpi['icon'], ReactNode> = {
  total: <PlaneIcon size={16} />,
  ready: <ShieldIcon size={16} />,
  'in-mission': <SendIcon size={16} />,
  maintenance: <WrenchIcon size={16} />,
  unavailable: <CircleOffIcon size={16} />,
  readiness: <GaugeIcon size={16} />,
  navigation: <NavigationIcon size={16} />,
};

export function DronesKpiCards() {
  const { droneKpis } = useStand();
  return (
    <div className={styles.grid}>
      {droneKpis.map((kpi) => (
        <article key={kpi.id} className={cn(styles.card, styles[kpi.tone])}>
          <header className={styles.head}>
            <span className={styles.label}>{kpi.label}</span>
            <span className={styles.icon}>{ICONS[kpi.icon]}</span>
          </header>

          <div className={styles.body}>
            <span className={styles.value}>{kpi.value}</span>
            {kpi.progress != null && (
              <div className={styles.progressWrap}>
                <ProgressBar
                  value={kpi.progress}
                  tone={kpi.tone}
                  className={styles.progressBar}
                />
                <span
                  className={cn(
                    styles.progressLabel,
                    kpi.tone === 'warning'
                      ? styles.progressWarning
                      : styles.progressNormal,
                  )}
                >
                  {kpi.progress}%
                </span>
              </div>
            )}
          </div>
        </article>
      ))}
    </div>
  );
}
