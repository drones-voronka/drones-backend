import { baseApi } from '@/services/api';
import type { AuthResult, LoginByKeyRequest } from './types';

/**
 * Auth endpoints injected into the single root API slice.
 *
 * Kept as `injectEndpoints` so the store only ever registers one RTK Query
 * reducer/middleware (see `src/services/api.ts`).
 */
export const authApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    loginByKey: build.mutation<AuthResult, LoginByKeyRequest>({
      query: (body) => ({
        url: '/auth/login',
        method: 'POST',
        body,
      }),
    }),
  }),
});

export const { useLoginByKeyMutation } = authApi;
