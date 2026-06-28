export const ROUTES = {
  HOME: '/',
  AUTH: '/auth',
  MISSIONS: '/missions',
  MISSION_NEW: '/missions/new',
  DRONES: '/drones',
  DRONE_DETAILS: '/drones/:id',
  INCIDENTS: '/incidents',
  NOT_FOUND: '*',
} as const;

export const buildDroneDetailsPath = (id: string) => `/drones/${id}`;
