import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { RootState } from '@/app/store';

interface DronesState {
  selectedId: string | null;
}

const initialState: DronesState = {
  selectedId: null,
};

const dronesSlice = createSlice({
  name: 'drones',
  initialState,
  reducers: {
    selectDrone(state, action: PayloadAction<string | null>) {
      state.selectedId = action.payload;
    },
  },
});

export const { selectDrone } = dronesSlice.actions;
export const dronesReducer = dronesSlice.reducer;

// Selectors
export const selectSelectedDroneId = (state: RootState) =>
  state.drones.selectedId;
