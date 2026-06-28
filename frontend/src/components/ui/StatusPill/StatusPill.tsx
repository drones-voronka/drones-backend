import type { ReactNode } from 'react';

import { cn } from '@/utils';
import styles from './StatusPill.module.scss';

export type Tone = 'normal' | 'warning' | 'critical' | 'info' | 'neutral';

interface StatusPillProps {
  children: ReactNode;
  tone?: Tone;
  /** Render a leading status dot. Defaults to true. */
  dot?: boolean;
  /** Tinted background pill vs. bare dot + label. */
  filled?: boolean;
  /** Smaller pill for dense tables. */
  compact?: boolean;
  className?: string;
}

/** Compact status indicator: coloured dot + label, optional tinted pill. */
export function StatusPill({
  children,
  tone = 'neutral',
  dot = true,
  filled = true,
  compact = false,
  className,
}: StatusPillProps) {
  return (
    <span
      className={cn(
        styles.pill,
        styles[tone],
        filled && styles.filled,
        compact && styles.compact,
        className,
      )}
    >
      {dot && <span className={styles.dot} aria-hidden="true" />}
      {children}
    </span>
  );
}
