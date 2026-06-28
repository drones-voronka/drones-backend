export interface Organization {
  id: string;
  name: string;
}

/** Payload returned by the backend on a successful authentication. */
export interface AuthResult {
  token: string;
  org: Organization;
}

/** Request body for access-key login. `key` is the full, de-segmented key. */
export interface LoginByKeyRequest {
  key: string;
}
