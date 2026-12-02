// Response types of the server API v1 (docs/CONTRACTS.md section 2, server/api.py).
// Will be replaced by types generated from OpenAPI in src/api/generated/.
import type { ScheduleDay } from '@/domain/types';

export type Coverage = 'auto' | 'manual' | 'photo';

export interface ProviderOut {
  id: string;
  name_uk: string;
  name_en: string;
  coverage: Coverage;
  queues: string[];
  source_label_uk: string;
  source_label_en: string;
  source_url: string;
  updated_at: string | null;
}

export interface RegionOut {
  id: string;
  name_uk: string;
  name_en: string;
  coverage: Coverage;
  available: boolean;
  providers: ProviderOut[];
  queues: string[];
}

export interface RegionsResponse {
  regions: RegionOut[];
  updated_at: string | null;
}

export interface ScheduleResponse {
  region: string;
  provider: string;
  queue: string;
  days: ScheduleDay[];
  updated_at: string | null;
  version_hash: string;
  changes_today: number;
}

export type OutageState = 'none' | 'suspected' | 'confirmed';

export interface OutageStatusResponse {
  state: OutageState;
  since: string | null;
  sources: string[];
  alert_active: boolean;
  risk: 'low' | 'elevated' | 'high';
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}
