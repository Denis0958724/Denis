// Settings are edited as a draft and applied only by the Save button (Denis's decision, 02_ДИЗАЙН.md 6.4б).
import { create } from 'zustand';

import type { Language, Location, ThemeMode } from './store';

/** Fields of the Settings screen that wait for Save. Absent means "unchanged". */
export interface SettingsDraft {
  themeMode?: ThemeMode;
  language?: Language;
  notifyLeadMinutes?: number;
  notificationsEnabled?: boolean;
  location?: Location;
}

/** What is applied now (the persisted settings store). */
export interface AppliedSettings {
  themeMode: ThemeMode;
  language: Language;
  notifyLeadMinutes: number;
  notificationsEnabled: boolean;
  region: string | null;
  queue: string | null;
  provider: string | null;
  address: string | null;
  buildingId: string | null;
}

function sameLocation(a: Location, applied: AppliedSettings): boolean {
  return (
    a.region === applied.region &&
    a.queue === applied.queue &&
    (a.provider ?? null) === applied.provider &&
    (a.address ?? null) === applied.address &&
    (a.buildingId ?? null) === applied.buildingId
  );
}

/** Drops every field that equals the applied value: changing something and changing it back is not "unsaved". */
export function normalizeDraft(draft: SettingsDraft, applied: AppliedSettings): SettingsDraft {
  const out: SettingsDraft = {};
  if (draft.themeMode !== undefined && draft.themeMode !== applied.themeMode) out.themeMode = draft.themeMode;
  if (draft.language !== undefined && draft.language !== applied.language) out.language = draft.language;
  if (draft.notifyLeadMinutes !== undefined && draft.notifyLeadMinutes !== applied.notifyLeadMinutes) {
    out.notifyLeadMinutes = draft.notifyLeadMinutes;
  }
  if (draft.notificationsEnabled !== undefined && draft.notificationsEnabled !== applied.notificationsEnabled) {
    out.notificationsEnabled = draft.notificationsEnabled;
  }
  if (draft.location !== undefined && !sameLocation(draft.location, applied)) out.location = draft.location;
  return out;
}

export function isDirty(draft: SettingsDraft, applied: AppliedSettings): boolean {
  return Object.keys(normalizeDraft(draft, applied)).length > 0;
}

/** The values the screen shows: the draft over the applied settings. */
export function viewOf(draft: SettingsDraft, applied: AppliedSettings): AppliedSettings {
  const loc = draft.location;
  return {
    themeMode: draft.themeMode ?? applied.themeMode,
    language: draft.language ?? applied.language,
    notifyLeadMinutes: draft.notifyLeadMinutes ?? applied.notifyLeadMinutes,
    notificationsEnabled: draft.notificationsEnabled ?? applied.notificationsEnabled,
    region: loc ? loc.region : applied.region,
    queue: loc ? loc.queue : applied.queue,
    provider: loc ? (loc.provider ?? null) : applied.provider,
    address: loc ? (loc.address ?? null) : applied.address,
    buildingId: loc ? (loc.buildingId ?? null) : applied.buildingId,
  };
}

interface DraftState {
  draft: SettingsDraft;
  /** Set by the Settings screen so the tab bar knows whether leaving needs the "Save changes?" question. */
  dirty: boolean;
  /** The tab the user tried to open while the draft was unsaved. */
  pendingLeave: string | null;
  patch: (patch: SettingsDraft) => void;
  replace: (draft: SettingsDraft) => void;
  clear: () => void;
  setDirty: (dirty: boolean) => void;
  setPendingLeave: (target: string | null) => void;
}

/** Not persisted on purpose: an unsaved draft does not outlive the session. */
export const useSettingsDraft = create<DraftState>((set) => ({
  draft: {},
  dirty: false,
  pendingLeave: null,
  patch: (patch) => set((s) => ({ draft: { ...s.draft, ...patch } })),
  replace: (draft) => set({ draft }),
  clear: () => set({ draft: {}, dirty: false, pendingLeave: null }),
  setDirty: (dirty) => set({ dirty }),
  setPendingLeave: (pendingLeave) => set({ pendingLeave }),
}));
