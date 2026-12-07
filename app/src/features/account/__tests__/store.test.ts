import { useDemoStore } from '@/demo/store';
import type { Device } from '@/domain/types';
import { useDevices } from '@/features/devices/store';
import { useSettings } from '@/features/settings/store';

// The stores persist to SQLite on a phone; in tests they keep everything in memory (jest hoists this mock).
jest.mock('@/storage/kv', () => {
  const mem = new Map<string, string>();
  return {
    kv: {
      getItem: async (k: string) => mem.get(k) ?? null,
      setItem: async (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: async (k: string) => {
        mem.delete(k);
      },
    },
  };
});

import { AccountError, type AccountBackend, type AccountUser } from '../backend';
import { resetAccountStoreForTests, useAccount } from '../store';
import { buildCloudPayload, type CloudUserDoc } from '../syncPayload';

const TEST_USER: AccountUser = {
  uid: 'uid_123',
  email: 'user@example.com',
  displayName: 'Olena',
};

const TEST_DEVICE: Device = {
  id: 'd_1',
  kind: 'power_station',
  name: 'EcoFlow River 2',
  capacityWh: 256,
  level: 0.75,
  levelAt: '2026-12-06T19:00:00.000Z',
  levelSource: 'manual',
  chargeInputW: 360,
  outputW: 300,
  priority: 1,
};

function makeMockBackend(opts: { configured?: boolean; remoteDoc?: CloudUserDoc | null } = {}) {
  const configured = opts.configured ?? true;
  let storedDoc: CloudUserDoc | null = opts.remoteDoc ?? null;
  let authListener: ((u: AccountUser | null) => void) | null = null;
  const calls = { reads: 0, writes: 0, deletes: 0, deleteUsers: 0, signOuts: 0 };

  const backend: AccountBackend = {
    isConfigured: () => configured,
    subscribeAuth: (cb) => {
      authListener = cb;
      cb(null);
      return () => {
        authListener = null;
      };
    },
    signInWithGoogle: async () => {
      if (authListener) authListener(TEST_USER);
      return TEST_USER;
    },
    signOut: async () => {
      calls.signOuts += 1;
      if (authListener) authListener(null);
    },
    readCloudDoc: async () => {
      calls.reads += 1;
      return storedDoc;
    },
    writeCloudDoc: async (_uid, doc) => {
      calls.writes += 1;
      storedDoc = doc;
    },
    deleteCloudDoc: async () => {
      calls.deletes += 1;
      storedDoc = null;
    },
    deleteAuthUser: async () => {
      calls.deleteUsers += 1;
      if (authListener) authListener(null);
    },
  };

  return {
    backend,
    calls,
    getStored: () => storedDoc,
    setStored: (doc: CloudUserDoc | null) => {
      storedDoc = doc;
    },
  };
}

describe('useAccount store (T-151)', () => {
  beforeEach(() => {
    useDemoStore.setState({ active: false, savedSnapshot: null });
    useDevices.setState({ devices: [] });
    useSettings.getState().resetAllData();
  });

  test('stays unconfigured and never calls backend when Firebase config is missing', async () => {
    const mock = makeMockBackend({ configured: false });
    resetAccountStoreForTests(mock.backend);
    useAccount.getState().init();

    expect(useAccount.getState().status).toBe('unconfigured');
    const ok = await useAccount.getState().signIn();
    expect(ok).toBe(false);
    expect(mock.calls.reads).toBe(0);
    expect(mock.calls.writes).toBe(0);
  });

  test('signs in, merges cloud devices into local state, keeps local devices on signOut, and deletes cloud copy on wipe', async () => {
    const remoteDoc = buildCloudPayload(
      {
        language: 'uk',
        themeMode: 'dark',
        region: 'kyiv-city',
        queue: '3.1',
        provider: 'dtek-kyiv',
        notifyLeadMinutes: 30,
      },
      [TEST_DEVICE],
      '2026-12-06T20:00:00.000Z',
    );
    const mock = makeMockBackend({ configured: true, remoteDoc });
    resetAccountStoreForTests(mock.backend);
    useAccount.getState().init();

    const ok = await useAccount.getState().signIn();
    expect(ok).toBe(true);
    expect(useAccount.getState().status).toBe('signed_in');
    expect(useAccount.getState().syncState).toBe('synced');
    expect(useDevices.getState().devices).toHaveLength(1);
    expect(useSettings.getState().region).toBe('kyiv-city');
    expect(useSettings.getState().onboarded).toBe(true);

    // Signing out preserves local data on the device
    await useAccount.getState().signOut();
    expect(useAccount.getState().status).toBe('signed_out');
    expect(useDevices.getState().devices).toHaveLength(1);

    // Sign back in and wipe cloud copy + auth user via deleteAccountAndCloudData
    await useAccount.getState().signIn();
    const deleted = await useAccount.getState().deleteAccountAndCloudData();
    expect(deleted).toBe(true);
    expect(mock.calls.deletes).toBe(1);
    expect(mock.calls.deleteUsers).toBe(1);
    expect(mock.getStored()).toBeNull();
    expect(useAccount.getState().status).toBe('signed_out');
  });

  test('demo mode (?demo=1) is completely isolated from cloud sync', async () => {
    const mock = makeMockBackend({ configured: true });
    resetAccountStoreForTests(mock.backend);
    useAccount.getState().init();
    useDemoStore.setState({ active: true });

    const signInOk = await useAccount.getState().signIn();
    expect(signInOk).toBe(false);
    expect(mock.calls.reads).toBe(0);
    expect(mock.calls.writes).toBe(0);

    // Even if already signed in before entering demo, syncNow refuses while demo is active
    useAccount.setState({ status: 'signed_in', user: TEST_USER });
    const syncOk = await useAccount.getState().syncNow();
    expect(syncOk).toBe(false);
    expect(mock.calls.reads).toBe(0);
    expect(mock.calls.writes).toBe(0);
  });

  test('offline error transitions syncState to offline without throwing or losing local data', async () => {
    const mock = makeMockBackend({ configured: true });
    mock.backend.readCloudDoc = async () => {
      throw new AccountError('offline');
    };
    resetAccountStoreForTests(mock.backend);
    useDevices.setState({ devices: [TEST_DEVICE] });
    useAccount.getState().init();

    await useAccount.getState().signIn();
    expect(useAccount.getState().status).toBe('signed_in');
    expect(useAccount.getState().syncState).toBe('offline');
    expect(useDevices.getState().devices).toHaveLength(1);
  });
});
