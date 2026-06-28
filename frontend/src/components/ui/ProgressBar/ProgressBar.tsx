import { cn, clamp } from '@/utils';
import type { Tone } from '@/components/ui/StatusPill';
import styles from './ProgressBar.module.scss';

interface ProgressBarProps {
  /** 0–100. */
  value: number;
  tone?: Tone;
  className?: string;
}

/** Thin horizontal progress track with a tone-coloured fill. */
export function ProgressBar({ value, tone = 'normal', className }: ProgressBarProps) {
  const pct = clamp(value, 0, 100);
  return (
    <div
      className={cn(styles.track, className)}
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className={cn(styles.fill, styles[tone])}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
