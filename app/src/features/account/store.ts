// Optional Google account & Firestore sync state (T-151).
// Strict invariants:
// - App works 100% offline and anonymously without sign-in.
// - Demo mode (?demo=1) is completely isolated: never reads from or writes to Firestore.
// - Street address and operator buildingId are never sent to Firestore.

import { create } from 'zustand';

import { useDemoStore } from '@/demo/store';
import { useDevices } from '@/features/devices/store';
import { useSettings } from '@/features/settings/store';
import { kv } from '@/storage/kv';

import { AccountError, type AccountBackend, type AccountErrorCode, type AccountUser } from './backend';
import { createFirebaseBackend } from './firebaseAdapter';
import { buildCloudPayload, mergeCloudSnapshot, type LocalSyncSnapshot } from './syncPayload';

export const ACCOUNT_META_KV_KEY = 'svitlo:account_meta.v1';

export type AccountStatus = 'unconfigured' | 'signed_out' | 'signing_in' | 'signed_in';
export type SyncState = 'idle' | 'syncing' | 'synced' | 'offline' | 'error';

export interface AccountState {
  status: AccountStatus;
  user: AccountUser | null;
  syncState: SyncState;
  lastSyncedAt: string | null;
  errorCode: AccountErrorCode | null;
  initialized: boolean;
  init: () => void;
  signIn: () => Promise<boolean>;
  signOut: () => Promise<void>;
  syncNow: () => Promise<boolean>;
  deleteCloudCopyAndSignOut: () => Promise<void>;
  deleteAccountAndCloudData: () => Promise<boolean>;
}

interface AccountMeta {
  localUpdatedAt: string | null;
  lastSyncedAt: string | null;
}

const SYNC_DEBOUNCE_MS = 2500;

let activeBackend: AccountBackend = createFirebaseBackend();
let unsubAuth: (() => void) | null = null;
let unsubDevices: (() => void) | null = null;
let unsubSettings: (() => void) | null = null;
let debounceTimer: ReturnType<typeof setTimeout> | null = null;
let applyingRemote = false;
let localUpdatedAt: string | null = null;

function isDemoActive(): boolean {
  return useDemoStore.getState().active;
}

async function loadMeta(): Promise<AccountMeta> {
  try {
    const raw = await kv.getItem(ACCOUNT_META_KV_KEY);
    if (!raw) return { localUpdatedAt: null, lastSyncedAt: null };
    const parsed = JSON.parse(raw) as Partial<AccountMeta>;
    return {
      localUpdatedAt: typeof parsed.localUpdatedAt === 'string' ? parsed.localUpdatedAt : null,
      lastSyncedAt: typeof parsed.lastSyncedAt === 'string' ? parsed.lastSyncedAt : null,
    };
  } catch {
    return { localUpdatedAt: null, lastSyncedAt: null };
  }
}

async function saveMeta(meta: AccountMeta): Promise<void> {
  await kv.setItem(ACCOUNT_META_KV_KEY, JSON.stringify(meta)).catch(() => undefined);
}

function captureLocalSnapshot(): LocalSyncSnapshot {
  const s = useSettings.getState();
  const d = useDevices.getState().devices;
  return {
    updatedAt: localUpdatedAt,
    language: s.language,
    themeMode: s.themeMode,
    region: s.region,
    queue: s.queue,
    provider: s.provider,
    address: s.address,
    buildingId: s.buildingId,
    notifyLeadMinutes: s.notifyLeadMinutes,
    onboarded: s.onboarded,
    devices: d,
  };
}

function applyMergedToLocal(merged: ReturnType<typeof mergeCloudSnapshot>): void {
  applyingRemote = true;
  try {
    const settings = useSettings.getState();
    settings.setLanguage(merged.settings.language);
    settings.setThemeMode(merged.settings.themeMode);
    settings.setNotifyLeadMinutes(merged.settings.notifyLeadMinutes);
    if (merged.settings.region && merged.settings.queue) {
      settings.setLocation({
        region: merged.settings.region,
        queue: merged.settings.queue,
        provider: merged.settings.provider,
        address: merged.settings.address,
        buildingId: merged.settings.buildingId,
      });
    }
    if (merged.settings.onboarded && !settings.onboarded) {
      settings.completeOnboarding();
    }
    useDevices.setState({ devices: merged.devices });
  } finally {
    applyingRemote = false;
  }
}

function classifySyncError(err: unknown): { syncState: SyncState; errorCode: AccountErrorCode } {
  const code = err instanceof AccountError ? err.code : 'unknown';
  if (code === 'offline') return { syncState: 'offline', errorCode: 'offline' };
  return { syncState: 'error', errorCode: code };
}

function scheduleAutoPush(): void {
  if (applyingRemote || isDemoActive()) return;
  const nowIso = new Date().toISOString();
  localUpdatedAt = nowIso;
  saveMeta({ localUpdatedAt, lastSyncedAt: useAccount.getState().lastSyncedAt }).catch(() => undefined);

  const { status, user } = useAccount.getState();
  if (status !== 'signed_in' || !user) return;

  if (debounceTimer) clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    debounceTimer = null;
    useAccount
      .getState()
      .syncNow()
      .catch(() => undefined);
  }, SYNC_DEBOUNCE_MS);
}

function wireLocalSubscriptions(): void {
  if (!unsubDevices) {
    unsubDevices = useDevices.subscribe((state, prev) => {
      if (state.devices !== prev.devices) scheduleAutoPush();
    });
  }
  if (!unsubSettings) {
    unsubSettings = useSettings.subscribe((state, prev) => {
      const changed =
        state.language !== prev.language ||
        state.themeMode !== prev.themeMode ||
        state.region !== prev.region ||
        state.queue !== prev.queue ||
        state.provider !== prev.provider ||
        state.notifyLeadMinutes !== prev.notifyLeadMinutes;
      if (changed) scheduleAutoPush();
    });
  }
}

async function performMergeSync(uid: string): Promise<boolean> {
  if (isDemoActive()) return false;
  useAccount.setState({ syncState: 'syncing', errorCode: null });
  try {
    const remote = await activeBackend.readCloudDoc(uid);
    const local = captureLocalSnapshot();
    const nowIso = new Date().toISOString();

    if (!remote) {
      const payload = buildCloudPayload(local, local.devices, nowIso);
      await activeBackend.writeCloudDoc(uid, payload);
      localUpdatedAt = nowIso;
      await saveMeta({ localUpdatedAt, lastSyncedAt: nowIso });
      useAccount.setState({ syncState: 'synced', lastSyncedAt: nowIso, errorCode: null });
      return true;
    }

    const merged = mergeCloudSnapshot(local, remote);
    if (merged.changedLocal) {
      applyMergedToLocal(merged);
    }
    if (merged.needsPush) {
      const payload = buildCloudPayload(merged.settings, merged.devices, nowIso);
      await activeBackend.writeCloudDoc(uid, payload);
      localUpdatedAt = nowIso;
    } else {
      localUpdatedAt = remote.updatedAt;
    }
    await saveMeta({ localUpdatedAt, lastSyncedAt: nowIso });
    useAccount.setState({ syncState: 'synced', lastSyncedAt: nowIso, errorCode: null });
    return true;
  } catch (err) {
    const { syncState, errorCode } = classifySyncError(err);
    useAccount.setState({ syncState, errorCode });
    return false;
  }
}

export const useAccount = create<AccountState>((set, get) => ({
  status: activeBackend.isConfigured() ? 'signed_out' : 'unconfigured',
  user: null,
  syncState: 'idle',
  lastSyncedAt: null,
  errorCode: null,
  initialized: false,

  init: () => {
    if (get().initialized) return;
    wireLocalSubscriptions();

    if (!activeBackend.isConfigured()) {
      set({ status: 'unconfigured', user: null, initialized: true });
      return;
    }

    set({ status: 'signed_out', initialized: true });
    loadMeta()
      .then((meta) => {
        localUpdatedAt = meta.localUpdatedAt;
        if (meta.lastSyncedAt) set({ lastSyncedAt: meta.lastSyncedAt });
      })
      .catch(() => undefined);

    unsubAuth = activeBackend.subscribeAuth((user) => {
      if (user) {
        set({ status: 'signed_in', user, errorCode: null });
        if (!isDemoActive()) {
          performMergeSync(user.uid).catch(() => undefined);
        }
      } else {
        if (debounceTimer) {
          clearTimeout(debounceTimer);
          debounceTimer = null;
        }
        set({ status: 'signed_out', user: null, syncState: 'idle' });
      }
    });
  },

  signIn: async () => {
    if (!activeBackend.isConfigured()) {
      set({ status: 'unconfigured', errorCode: 'unconfigured' });
      return false;
    }
    if (isDemoActive()) return false;
    set({ status: 'signing_in', errorCode: null });
    try {
      const user = await activeBackend.signInWithGoogle();
      set({ status: 'signed_in', user, errorCode: null });
      await performMergeSync(user.uid);
      return true;
    } catch (err) {
      const code = err instanceof AccountError ? err.code : 'unknown';
      set({
        status: 'signed_out',
        user: null,
        errorCode: code === 'popup_closed' ? null : code,
      });
      return false;
    }
  },

  signOut: async () => {
    if (debounceTimer) {
      clearTimeout(debounceTimer);
      debounceTimer = null;
    }
    try {
      await activeBackend.signOut();
    } catch {
      // Clear local auth state even if network signOut fails.
    }
    set({
      status: activeBackend.isConfigured() ? 'signed_out' : 'unconfigured',
      user: null,
      syncState: 'idle',
      errorCode: null,
    });
  },

  syncNow: async () => {
    const { status, user } = get();
    if (status !== 'signed_in' || !user || isDemoActive()) return false;
    return performMergeSync(user.uid);
  },

  deleteCloudCopyAndSignOut: async () => {
    if (debounceTimer) {
      clearTimeout(debounceTimer);
      debounceTimer = null;
    }
    const { user } = get();
    if (user && activeBackend.isConfigured()) {
      await activeBackend.deleteCloudDoc(user.uid).catch(() => undefined);
      await activeBackend.signOut().catch(() => undefined);
    }
    localUpdatedAt = null;
    await kv.removeItem(ACCOUNT_META_KV_KEY).catch(() => undefined);
    set({
      status: activeBackend.isConfigured() ? 'signed_out' : 'unconfigured',
      user: null,
      syncState: 'idle',
      lastSyncedAt: null,
      errorCode: null,
    });
  },

  deleteAccountAndCloudData: async () => {
    if (debounceTimer) {
      clearTimeout(debounceTimer);
      debounceTimer = null;
    }
    const { user } = get();
    if (!user || !activeBackend.isConfigured() || isDemoActive()) return false;
    set({ syncState: 'syncing', errorCode: null });
    try {
      await activeBackend.deleteCloudDoc(user.uid);
      await activeBackend.deleteAuthUser();
      localUpdatedAt = null;
      await kv.removeItem(ACCOUNT_META_KV_KEY).catch(() => undefined);
      set({
        status: 'signed_out',
        user: null,
        syncState: 'idle',
        lastSyncedAt: null,
        errorCode: null,
      });
      return true;
    } catch (err) {
      const code = err instanceof AccountError ? err.code : 'unknown';
      set({ syncState: code === 'offline' ? 'offline' : 'error', errorCode: code });
      return false;
    }
  },
}));

/** Test helper to swap the backend and reset store subscriptions cleanly. */
export function resetAccountStoreForTests(backend: AccountBackend): void {
  if (debounceTimer) {
    clearTimeout(debounceTimer);
    debounceTimer = null;
  }
  if (unsubAuth) {
    unsubAuth();
    unsubAuth = null;
  }
  if (unsubDevices) {
    unsubDevices();
    unsubDevices = null;
  }
  if (unsubSettings) {
    unsubSettings();
    unsubSettings = null;
  }
  localUpdatedAt = null;
  applyingRemote = false;
  activeBackend = backend;
  useAccount.setState({
    status: backend.isConfigured() ? 'signed_out' : 'unconfigured',
    user: null,
    syncState: 'idle',
    lastSyncedAt: null,
    errorCode: null,
    initialized: false,
  });
}
