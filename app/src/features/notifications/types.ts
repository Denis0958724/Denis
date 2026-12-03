import type { PushTarget } from '@/api/types';
import type { Language } from '@/features/settings/store';

export type LocalPermissionStatus = 'granted' | 'denied' | 'undetermined' | 'unsupported';

export interface LocalSyncResult {
  supported: boolean;
  cancelled: number;
  scheduled: number;
}

export interface PushSyncParams {
  region: string;
  queue: string;
  provider?: string | null;
  lang: Language;
  leadMinutes: number;
}

export type PushResultStatus =
  | 'subscribed'
  | 'denied'
  | 'unsupported'
  | 'server_unconfigured'
  | 'error';

export interface PushResult {
  status: PushResultStatus;
  target?: PushTarget;
  reason?: string;
}
