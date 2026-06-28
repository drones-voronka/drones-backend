import { cn } from '@/utils';
import type { Tone } from '@/components/ui/StatusPill';
import styles from './CountBadge.module.scss';

interface CountBadgeProps {
  count: number;
  tone?: Tone;
  className?: string;
}

/** Small solid count badge (notifications, list totals). */
export function CountBadge({ count, tone = 'critical', className }: CountBadgeProps) {
  return (
    <span className={cn(styles.badge, styles[tone], className)}>{count}</span>
  );
}
