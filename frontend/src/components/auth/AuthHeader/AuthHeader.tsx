import { Logo } from '@/components/ui/Logo';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { ShieldCheckIcon } from '@/components/icons';
import styles from './AuthHeader.module.scss';

/** Top bar of the auth screen: brand lockup + secure-contour status. */
export function AuthHeader() {
  return (
    <header className={styles.header}>
      <Logo size="sm" />
      <StatusBadge tone="success" icon={<ShieldCheckIcon size={16} />}>
        Защищённый контур активен
      </StatusBadge>
    </header>
  );
}
