import type { ReactNode } from 'react';

import { cn } from '@/utils';
import styles from './Divider.module.scss';

interface DividerProps {
  /** Optional centred label (e.g. "или"). Renders a plain rule when omitted. */
  label?: ReactNode;
  className?: string;
}

/** Horizontal rule, optionally with a centred label. */
export function Divider({ label, className }: DividerProps) {
  if (label === undefined) {
    return <hr className={cn(styles.rule, className)} />;
  }

  return (
    <div className={cn(styles.divider, className)} role="separator">
      <span className={styles.line} />
      <span className={styles.label}>{label}</span>
      <span className={styles.line} />
    </div>
  );
}
