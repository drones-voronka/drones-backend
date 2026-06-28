import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { AuthResult, Organization } from './types';

const TOKEN_STORAGE_KEY = 'token';

interface AuthState {
  token: string | null;
  org: Organization | null;
}

const initialState: AuthState = {
  token: localStorage.getItem(TOKEN_STORAGE_KEY),
  org: null,
};

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    setCredentials(state, action: PayloadAction<AuthResult>) {
      state.token = action.payload.token;
      state.org = action.payload.org;
      // `services/api.ts` reads the token from localStorage for every request.
      localStorage.setItem(TOKEN_STORAGE_KEY, action.payload.token);
    },
    logout(state) {
      state.token = null;
      state.org = null;
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    },
  },
  selectors: {
    selectIsAuthenticated: (state) => Boolean(state.token),
    selectOrganization: (state) => state.org,
  },
});

export const { setCredentials, logout } = authSlice.actions;
export const { selectIsAuthenticated, selectOrganization } =
  authSlice.selectors;
export const authReducer = authSlice.reducer;
