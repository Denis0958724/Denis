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
  address_lookup?: boolean;
  address_needs_city?: boolean;
}

export interface RegionOut {
  id: string;
  name_uk: string;
  name_en: string;
  coverage: Coverage;
  available: boolean;
  address_lookup?: boolean;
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
export type OutageSourceKind = 'schedule_emergency' | 'official_channel' | 'user_reports' | 'air_alert';

export interface OutageSourceOut {
  kind: OutageSourceKind;
  label_uk: string;
  label_en: string;
  observed_at: string;
  url: string | null;
}

export type OutageReportState = 'off' | 'on';

export interface OutageReportRequest {
  region: string;
  queue: string;
  state: OutageReportState;
  device_id_hash: string;
}

export interface OutageStatusResponse {
  region: string;
  queue: string;
  state: OutageState;
  since: string | null;
  sources: OutageSourceOut[];
  alert_active: boolean | null;
  risk: 'low' | 'elevated' | 'high';
  updated_at: string;
}

export interface VapidKeyResponse {
  public_key: string;
  updated_at: string;
}

export interface WebPushKeys {
  p256dh: string;
  auth: string;
}

export interface WebPushSubscription {
  endpoint: string;
  keys: WebPushKeys;
}

export interface PushTarget {
  kind: 'expo' | 'webpush';
  token?: string | null;
  subscription?: WebPushSubscription | null;
}

export interface PushSubscribeRequest extends PushTarget {
  region: string;
  queue: string;
  provider?: string | null;
  lang: 'uk' | 'en';
  lead_minutes?: number | null;
}

export interface PushUnsubscribeRequest extends PushTarget {
  region?: string | null;
  queue?: string | null;
  provider?: string | null;
  lang?: 'uk' | 'en' | null;
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}
