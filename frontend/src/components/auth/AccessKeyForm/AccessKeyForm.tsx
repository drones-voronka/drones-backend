import { useState, type ChangeEvent, type FormEvent } from 'react';

import { Button } from '@/components/ui/Button';
import { useAccessKeyAuth } from '@/features/auth';
import styles from './AccessKeyForm.module.scss';

/**
 * Блок «Ключ доступа»: ввод ключа целиком и отправка. Хранит локальное
 * состояние формы и делегирует аутентификацию в `useAccessKeyAuth`.
 * Ключ выдаётся бэкендом (X-Access-Key), напр. `iidea-demo`, `iidea-op-1`.
 */
export function AccessKeyForm() {
  const [key, setKey] = useState('');
  const { login, isLoading, error } = useAccessKeyAuth();

  const isComplete = key.trim().length > 0;

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    setKey(event.target.value);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!isComplete || isLoading) return;
    await login(key.trim());
  };

  return (
    <form className={styles.form} onSubmit={handleSubmit} noValidate>
      <h2 className={styles.title}>Ключ доступа</h2>

      <input
        className={styles.keyInput}
        type="text"
        value={key}
        onChange={handleChange}
        placeholder="например, iidea-demo"
        autoComplete="off"
        autoCapitalize="off"
        autoCorrect="off"
        spellCheck={false}
        aria-label="Ключ доступа"
        aria-invalid={Boolean(error)}
        disabled={isLoading}
      />

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : (
        <p className={styles.hint}>
          Ключ выдаётся администратором вашей организации
        </p>
      )}

      <Button
        type="submit"
        size="lg"
        fullWidth
        disabled={!isComplete || isLoading}
      >
        {isLoading ? 'Проверяем…' : 'Войти по ключу'}
      </Button>
    </form>
  );
}
