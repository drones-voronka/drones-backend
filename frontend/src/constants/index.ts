export * from './routes';

export const APP_NAME = 'Drones';

/** Brand wordmark shown in the logo lockup. */
export const APP_BRAND = 'ГАГАРКА';

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api';

// How often realtime panels refetch, ms.
export const POLLING_INTERVAL = 5000;
