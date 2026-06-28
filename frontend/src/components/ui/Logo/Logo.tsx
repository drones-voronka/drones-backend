import { EagleMark } from '@/components/icons';
import { APP_BRAND } from '@/constants';
import { cn } from '@/utils';
import styles from './Logo.module.scss';

type Size = 'sm' | 'lg';

const MARK_SIZE: Record<Size, number> = {
  sm: 34,
  lg: 48,
};

interface LogoProps {
  size?: Size;
  /** Hide the wordmark and show only the eagle mark. */
  iconOnly?: boolean;
  className?: string;
}

/** Brand lockup: eagle mark + "ГАГАРКА" wordmark (Unbounded). */
export function Logo({ size = 'sm', iconOnly = false, className }: LogoProps) {
  return (
    <span className={cn(styles.logo, styles[size], className)}>
      <EagleMark size={MARK_SIZE[size]} className={styles.mark} />
      {!iconOnly && <span className={styles.wordmark}>{APP_BRAND}</span>}
    </span>
  );
}
