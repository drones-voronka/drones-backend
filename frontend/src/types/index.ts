// Shared domain types live here. Feature-specific types can stay in the feature folder.

export interface Drone {
  id: string;
  name: string;
  model: string;
  status: DroneStatus;
  battery: number; // 0..100
  location?: GeoPoint;
  updatedAt: string;
}

export type DroneStatus = 'idle' | 'flying' | 'charging' | 'offline' | 'error';

export interface GeoPoint {
  lat: number;
  lng: number;
  alt?: number;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}
