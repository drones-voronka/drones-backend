import { baseApi } from '@/services/api';
import type { Drone } from '@/types';

// Inject drone endpoints into the single root api slice.
export const dronesApi = baseApi.injectEndpoints({
  endpoints: (builder) => ({
    getDrones: builder.query<Drone[], void>({
      query: () => '/drones',
      providesTags: (result) =>
        result
          ? [
              ...result.map(({ id }) => ({ type: 'Drone' as const, id })),
              { type: 'Drone' as const, id: 'LIST' },
            ]
          : [{ type: 'Drone' as const, id: 'LIST' }],
    }),
    getDroneById: builder.query<Drone, string>({
      query: (id) => `/drones/${id}`,
      providesTags: (_result, _err, id) => [{ type: 'Drone', id }],
    }),
  }),
  overrideExisting: false,
});

export const { useGetDronesQuery, useGetDroneByIdQuery } = dronesApi;
