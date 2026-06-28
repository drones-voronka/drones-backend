import { AuthHeader, LoginPanel } from '@/components/auth';
import styles from './AuthPage.module.scss';

/**
 * Full-screen authentication route ("Вход в защитный контур").
 * Standalone chrome (its own header), so it sits outside the app `Layout`.
 */
export function AuthPage() {
  // Placeholders for the alternative flows — wire to real routes/SDKs later.
  const handleConnectUsbKey = () => {
    // TODO: integrate WebUSB / hardware-key challenge.
  };
  const handleRegister = () => {
    // TODO: navigate to the organization registration flow.
  };

  return (
    <div className={styles.page}>
      <div className={styles.grid} aria-hidden="true" />
      <AuthHeader />
      <main className={styles.main}>
        <LoginPanel
          onConnectUsbKey={handleConnectUsbKey}
          onRegister={handleRegister}
        />
      </main>
    </div>
  );
}
