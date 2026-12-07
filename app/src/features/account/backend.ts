// Platform-agnostic interface for optional Google sign-in and per-user Firestore sync (T-151).

import type { CloudUserDoc } from './syncPayload';

export interface AccountUser {
  uid: string;
  email: string | null;
  displayName: string | null;
}

export type AccountErrorCode =
  | 'unconfigured'
  | 'unsupported_platform'
  | 'popup_closed'
  | 'popup_blocked'
  | 'unauthorized_domain'
  | 'offline'
  | 'permission_denied'
  | 'requires_recent_login'
  | 'unknown';

export class AccountError extends Error {
  constructor(
    readonly code: AccountErrorCode,
    message?: string,
  ) {
    super(message ?? code);
    this.name = 'AccountError';
  }
}

export interface AccountBackend {
  isConfigured(): boolean;
  subscribeAuth(onUser: (user: AccountUser | null) => void): () => void;
  signInWithGoogle(): Promise<AccountUser>;
  signOut(): Promise<void>;
  readCloudDoc(uid: string): Promise<CloudUserDoc | null>;
  writeCloudDoc(uid: string, doc: CloudUserDoc): Promise<void>;
  deleteCloudDoc(uid: string): Promise<void>;
  deleteAuthUser(): Promise<void>;
}
