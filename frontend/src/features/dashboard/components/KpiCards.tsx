import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

import {
  RocketIcon,
  SendIcon,
  WifiOffIcon,
  NavigationIcon,
  ArrowRightIcon,
} from '@/components/icons';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import type { KpiStat } from '../types';
import styles from './KpiCards.module.scss';

const ICONS: Record<KpiStat['icon'], ReactNode> = {
  mission: <RocketIcon size={16} />,
  drone: <SendIcon size={16} />,
  'signal-lost': <WifiOffIcon size={16} />,
  navigation: <NavigationIcon size={16} />,
};

export function KpiCards() {
  const { kpi } = useStand();
  return (
    <div className={styles.grid}>
      {kpi.map((stat) => (
        <article key={stat.id} className={cn(styles.card, styles[stat.tone])}>
          <header className={styles.head}>
            <span className={styles.label}>{stat.label}</span>
            <span className={styles.icon}>{ICONS[stat.icon]}</span>
          </header>

          <div className={styles.valueRow}>
            <span className={styles.value}>{stat.value}</span>
            {stat.progress != null && (
              <div className={styles.progress}>
                <div className={styles.track}>
                  <div
                    className={styles.fill}
                    style={{ width: `${stat.progress}%` }}
                  />
                </div>
                <span className={styles.progressValue}>{stat.progress}%</span>
              </div>
            )}
          </div>

          <p className={styles.caption}>{stat.caption}</p>

          <Link to={stat.action.to} className={styles.action}>
            {stat.action.label}
            <ArrowRightIcon size={14} />
          </Link>
        </article>
      ))}
    </div>
  );
}
