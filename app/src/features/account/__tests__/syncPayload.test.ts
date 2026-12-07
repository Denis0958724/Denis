import type { Device } from '@/domain/types';

import { getFirebaseConfig, isFirebaseConfigured } from '../config';
import {
  buildCloudPayload,
  CLOUD_SCHEMA_VERSION,
  mergeCloudSnapshot,
  sanitizeDevice,
  validateCloudPayload,
  type LocalSyncSnapshot,
} from '../syncPayload';

const BASE_DEVICE: Device = {
  id: 'd_pb1',
  kind: 'powerbank',
  name: 'Baseus 20000',
  capacityWh: 74,
  level: 0.8,
  levelAt: '2026-12-06T18:00:00.000Z',
  levelSource: 'manual',
  chargeInputW: 65,
  outputW: 65,
  priority: 1,
};

describe('account config & syncPayload (T-151)', () => {
  test('getFirebaseConfig returns null unless all 4 required vars are present', () => {
    expect(getFirebaseConfig({})).toBeNull();
    expect(isFirebaseConfigured({ apiKey: 'k', authDomain: 'a.firebaseapp.com', projectId: 'p' })).toBe(false);
    expect(
      getFirebaseConfig({
        apiKey: ' AIzaTest ',
        authDomain: 'svitlo.firebaseapp.com',
        projectId: 'svitlo-planer',
        appId: '1:123:web:abc',
      }),
    ).toEqual({
      apiKey: 'AIzaTest',
      authDomain: 'svitlo.firebaseapp.com',
      projectId: 'svitlo-planer',
      appId: '1:123:web:abc',
    });
  });

  test('buildCloudPayload never includes street address or buildingId and strips undefined device keys', () => {
    const deviceWithUndefined: Device = {
      ...BASE_DEVICE,
      catalogId: undefined,
      drawW: undefined,
      poweredBy: undefined,
    };
    const payload = buildCloudPayload(
      {
        language: 'uk',
        themeMode: 'dark',
        region: 'kyiv-city',
        queue: '3.1',
        provider: 'dtek-kyiv',
        notifyLeadMinutes: 30,
      },
      [deviceWithUndefined],
      '2026-12-06T20:00:00.000Z',
    );

    expect(payload.schemaVersion).toBe(CLOUD_SCHEMA_VERSION);
    expect(Object.keys(payload.settings).sort()).toEqual([
      'language',
      'notifyLeadMinutes',
      'provider',
      'queue',
      'region',
      'themeMode',
    ]);
    expect('address' in payload.settings).toBe(false);
    expect('buildingId' in payload.settings).toBe(false);
    expect(payload.devices).toHaveLength(1);
    expect('catalogId' in payload.devices[0]).toBe(false);
    expect('drawW' in payload.devices[0]).toBe(false);
    expect('poweredBy' in payload.devices[0]).toBe(false);
  });

  test('validateCloudPayload rejects invalid schema and keeps valid docs', () => {
    expect(validateCloudPayload(null)).toBeNull();
    expect(validateCloudPayload({ schemaVersion: 2, updatedAt: '2026-12-06T20:00:00Z', settings: {}, devices: [] })).toBeNull();
    expect(sanitizeDevice({ id: 'bad', kind: 'unknown_kind' })).toBeNull();

    const valid = buildCloudPayload(
      {
        language: 'en',
        themeMode: 'light',
        region: 'lviv',
        queue: '2.2',
        provider: null,
        notifyLeadMinutes: 15,
      },
      [BASE_DEVICE],
      '2026-12-06T20:00:00.000Z',
    );
    expect(validateCloudPayload(valid)).toEqual(valid);
  });

  test('mergeCloudSnapshot unions devices by newest levelAt and preserves local address when queue matches', () => {
    const local: LocalSyncSnapshot = {
      updatedAt: '2026-12-06T19:00:00.000Z',
      language: 'uk',
      themeMode: 'auto',
      region: 'kyiv-city',
      queue: '3.1',
      provider: 'dtek-kyiv',
      address: 'вул. Хрещатик, 1',
      buildingId: 'bld_123',
      notifyLeadMinutes: 30,
      onboarded: true,
      devices: [
        BASE_DEVICE,
        { ...BASE_DEVICE, id: 'd_local_only', name: 'Router', kind: 'router', capacityWh: null, chargeInputW: 0, drawW: 9 },
      ],
    };
    const remote = buildCloudPayload(
      {
        language: 'uk',
        themeMode: 'dark',
        region: 'kyiv-city',
        queue: '3.1',
        provider: 'dtek-kyiv',
        notifyLeadMinutes: 15,
      },
      [
        { ...BASE_DEVICE, level: 0.45, levelAt: '2026-12-06T21:00:00.000Z' },
        { ...BASE_DEVICE, id: 'd_remote_only', name: 'Bluetti AC50B', kind: 'power_station', capacityWh: 448 },
      ],
      '2026-12-06T21:05:00.000Z',
    );

    const merged = mergeCloudSnapshot(local, remote);
    expect(merged.changedLocal).toBe(true);
    expect(merged.needsPush).toBe(true);
    expect(merged.settings.themeMode).toBe('dark');
    expect(merged.settings.notifyLeadMinutes).toBe(15);
    // Same region/queue/provider -> local street address stays intact on device
    expect(merged.settings.address).toBe('вул. Хрещатик, 1');
    expect(merged.settings.buildingId).toBe('bld_123');
    // Devices unioned, d_pb1 updated to newer remote 0.45
    expect(merged.devices.map((d) => d.id).sort()).toEqual(['d_local_only', 'd_pb1', 'd_remote_only']);
    expect(merged.devices.find((d) => d.id === 'd_pb1')?.level).toBe(0.45);
  });

  test('mergeCloudSnapshot adopts remote location on fresh device and clears stale local address if queue changed', () => {
    const freshLocal: LocalSyncSnapshot = {
      updatedAt: null,
      language: 'uk',
      themeMode: 'auto',
      region: null,
      queue: null,
      provider: null,
      address: null,
      buildingId: null,
      notifyLeadMinutes: 30,
      onboarded: false,
      devices: [],
    };
    const remote = buildCloudPayload(
      {
        language: 'uk',
        themeMode: 'light',
        region: 'odesa',
        queue: '4.1',
        provider: 'dtek-odesa',
        notifyLeadMinutes: 60,
      },
      [BASE_DEVICE],
      '2026-12-06T21:00:00.000Z',
    );

    const mergedFresh = mergeCloudSnapshot(freshLocal, remote);
    expect(mergedFresh.settings.region).toBe('odesa');
    expect(mergedFresh.settings.queue).toBe('4.1');
    expect(mergedFresh.settings.onboarded).toBe(true);
    expect(mergedFresh.devices).toHaveLength(1);
    expect(mergedFresh.needsPush).toBe(false);

    const movedLocal: LocalSyncSnapshot = {
      ...freshLocal,
      updatedAt: '2026-12-06T10:00:00.000Z',
      region: 'kyiv-city',
      queue: '3.1',
      provider: 'dtek-kyiv',
      address: 'вул. Стара, 5',
      buildingId: 'old_bld',
      onboarded: true,
    };
    const mergedMoved = mergeCloudSnapshot(movedLocal, remote);
    expect(mergedMoved.settings.region).toBe('odesa');
    expect(mergedMoved.settings.address).toBeNull();
    expect(mergedMoved.settings.buildingId).toBeNull();
  });
});
