import { type SerializedError } from '@reduxjs/toolkit';
import { type FetchBaseQueryError } from '@reduxjs/toolkit/query';

type ApiError = FetchBaseQueryError | SerializedError;

const STATUS_MESSAGES: Record<number, string> = {
  401: 'Неверный ключ доступа. Проверьте и попробуйте снова.',
  403: 'Доступ к этому контуру запрещён.',
  404: 'Сервис авторизации недоступен.',
  429: 'Слишком много попыток. Попробуйте позже.',
};

/** Maps an RTK Query error into a user-facing Russian message. */
export function getApiErrorMessage(error: ApiError): string {
  if ('status' in error) {
    if (typeof error.status === 'number') {
      return (
        STATUS_MESSAGES[error.status] ??
        `Ошибка сервера (${error.status}). Попробуйте позже.`
      );
    }
    // Network / parsing failures (no HTTP status).
    return 'Не удалось связаться с сервером. Проверьте подключение.';
  }

  return error.message ?? 'Произошла непредвиденная ошибка.';
}
