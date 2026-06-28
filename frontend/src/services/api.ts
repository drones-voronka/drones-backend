import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';

/**
 * Single root RTK Query API. Feature endpoints are added via `baseApi.injectEndpoints`
 * in each feature's *Api.ts file, so the store only ever registers one api slice.
 */
export const baseApi = createApi({
  reducerPath: 'api',
  baseQuery: fetchBaseQuery({
    baseUrl: import.meta.env.VITE_API_BASE_URL ?? '/api',
    prepareHeaders: (headers) => {
      // Бэкенд авторизует по X-Access-Key; токен === сам ключ доступа.
      const token = localStorage.getItem('token');
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
        headers.set('X-Access-Key', token);
      }
      return headers;
    },
  }),
  // Register cache tags here as features grow.
  tagTypes: ['Drone'],
  endpoints: () => ({}),
});
