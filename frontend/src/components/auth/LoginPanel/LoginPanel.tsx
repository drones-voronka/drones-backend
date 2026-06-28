import { AccessKeyForm } from '@/components/auth/AccessKeyForm';
import { KeyIcon, LockIcon, UsersIcon } from '@/components/icons';
import { Button } from '@/components/ui/Button';
import { Divider } from '@/components/ui/Divider';
import { Logo } from '@/components/ui/Logo';
import styles from './LoginPanel.module.scss';

interface LoginPanelProps {
  /** Invoked when the user chooses the hardware USB-key flow. */
  onConnectUsbKey?: () => void;
  /** Invoked when the user wants to register a new organization. */
  onRegister?: () => void;
}

/**
 * The authentication card: brand, intro, access-key form and the alternative
 * sign-in methods. Purely presentational — auth side effects live in
 * `AccessKeyForm` / the parent's handlers.
 */
export function LoginPanel({ onConnectUsbKey, onRegister }: LoginPanelProps) {
  return (
    <section className={styles.panel} aria-labelledby="auth-title">
      <Logo size="lg" className={styles.brand} />

      <div className={styles.intro}>
        <span className={styles.lock} aria-hidden="true">
          <LockIcon size={24} />
        </span>
        <div className={styles.introText}>
          <h1 id="auth-title" className={styles.title}>
            Вход в защитный контур
          </h1>
          <p className={styles.subtitle}>
            Выберите способ подтверждения доступа к организации
          </p>
        </div>
      </div>

      <AccessKeyForm />

      <Divider label="или" />

      <Button
        variant="secondary"
        size="lg"
        fullWidth
        leftIcon={<KeyIcon size={24} />}
        onClick={onConnectUsbKey}
      >
        Подключить USB-ключ
      </Button>

      <Button
        variant="secondary"
        size="lg"
        fullWidth
        leftIcon={<UsersIcon size={24} />}
        onClick={onRegister}
      >
        Зарегистрировать организацию
      </Button>
    </section>
  );
}
