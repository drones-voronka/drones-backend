import { configureStore } from '@reduxjs/toolkit';

import { baseApi } from '@/services/api';
import { authReducer } from '@/features/auth';
import { dronesReducer } from '@/features/drones/dronesSlice';

export const store = configureStore({
  reducer: {
    [baseApi.reducerPath]: baseApi.reducer,
    auth: authReducer,
    drones: dronesReducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware().concat(baseApi.middleware),
});

// Inferred types: { drones: DronesState, [baseApi.reducerPath]: ... }
export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
