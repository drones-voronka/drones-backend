import type { ReactNode } from 'react';

import { cn } from '@/utils';
import styles from './StatusBadge.module.scss';

type Tone = 'success' | 'danger' | 'muted';

interface StatusBadgeProps {
  children: ReactNode;
  tone?: Tone;
  /** Optional leading icon; falls back to a coloured status dot. */
  icon?: ReactNode;
  className?: string;
}

/** Pill badge with a status indicator and a short label. */
export function StatusBadge({
  children,
  tone = 'success',
  icon,
  className,
}: StatusBadgeProps) {
  return (
    <span className={cn(styles.badge, styles[tone], className)}>
      {icon ? (
        <span className={styles.icon}>{icon}</span>
      ) : (
        <span className={styles.dot} aria-hidden="true" />
      )}
      <span className={styles.label}>{children}</span>
    </span>
  );
}
