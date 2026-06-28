import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAppDispatch } from '@/app/hooks';
import { ROUTES } from '@/constants';
import { useLoginByKeyMutation } from './authApi';
import { setCredentials } from './authSlice';
import { getApiErrorMessage } from './errors';

interface UseAccessKeyAuth {
  /** Submits the access key; resolves to `true` on success. */
  login: (key: string) => Promise<boolean>;
  isLoading: boolean;
  /** Human-readable error message, or `null` when there is none. */
  error: string | null;
}

/**
 * Orchestrates access-key authentication: calls the API, stores the returned
 * credentials, and redirects into the app on success. UI components stay free
 * of side effects and only render the returned state.
 */
export function useAccessKeyAuth(): UseAccessKeyAuth {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const [loginByKey, { isLoading, error }] = useLoginByKeyMutation();

  const login = useCallback(
    async (key: string) => {
      try {
        const result = await loginByKey({ key }).unwrap();
        dispatch(setCredentials(result));
        navigate(ROUTES.HOME, { replace: true });
        return true;
      } catch {
        // Error surfaced via the `error` field below; nothing to do here.
        return false;
      }
    },
    [loginByKey, dispatch, navigate],
  );

  return {
    login,
    isLoading,
    error: error ? getApiErrorMessage(error) : null,
  };
}
