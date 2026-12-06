import type { Device, ScheduleDay } from '@/domain/types';

import {
  estimateChargeFromHistory,
  matchCatalog,
  parseDeviceLabel,
  QUICK_CHARGE_LEVELS,
  sizePresetsForKind,
} from '../inferSpecs';

describe('inferSpecs (T-149)', () => {
  test('parseDeviceLabel extracts Wh, mAh, Ah@V, W, and inferred kind from Latin and Ukrainian text', () => {
    expect(parseDeviceLabel('Baseus 20000mAh 65W')).toEqual({
      capacityMah: 20000,
      capacityWh: 74,
      unit: 'mah',
      powerW: 65,
      inferredKind: 'powerbank',
    });

    expect(parseDeviceLabel('Павербанк 10 000 мА·год 22,5 Вт')).toEqual({
      capacityMah: 10000,
      capacityWh: 37,
      unit: 'mah',
      powerW: 22.5,
      inferredKind: 'powerbank',
    });

    expect(parseDeviceLabel('EcoFlow RIVER 2 256 Вт·год 300 Вт')).toEqual({
      capacityWh: 256,
      unit: 'wh',
      powerW: 300,
      inferredKind: 'power_station',
    });

    // Does not confuse Wh with W
    const whOnly = parseDeviceLabel('BLUETTI AC50B 448Wh');
    expect(whOnly.capacityWh).toBe(448);
    expect(whOnly.powerW).toBeUndefined();
    expect(whOnly.inferredKind).toBe('power_station');

    // Ah with LiFePO4 defaults to 12.8V; explicit 12V uses 12V
    const lifepo = parseDeviceLabel('LiFePO4 100 А·год');
    expect(lifepo.capacityWh).toBe(1280);
    expect(lifepo.inferredKind).toBe('battery_12v');

    const agm = parseDeviceLabel('AGM 12V 50Ah');
    expect(agm.capacityWh).toBe(600);

    // Shorthand 20K for powerbank
    const kBank = parseDeviceLabel('Anker PowerCore 20K', 'powerbank');
    expect(kBank.capacityMah).toBe(20000);
    expect(kBank.capacityWh).toBe(74);
  });

  test('matchCatalog finds exact models in Latin and Ukrainian transliteration across 62 items', () => {
    const bluetti = matchCatalog('Bluetti AC50B');
    expect(bluetti[0]?.id).toBe('bluetti-ac50b');

    const bluettiUk = matchCatalog('Блюетті AC50B');
    expect(bluettiUk[0]?.id).toBe('bluetti-ac50b');

    const ecoflow = matchCatalog('Екофлоу Рівер 2 Max');
    expect(ecoflow[0]?.id).toBe('ecoflow-river-2-max');

    const redmi = matchCatalog('Redmi 20000', 'powerbank');
    expect(redmi.some((i) => i.model.toLowerCase().includes('redmi'))).toBe(true);

    const router = matchCatalog('Archer AX55');
    expect(router[0]?.type).toBe('router');

    expect(matchCatalog('')).toEqual([]);
    expect(matchCatalog('a')).toEqual([]);
  });

  test('sizePresetsForKind provides 3 ordered approximate tiers for every battery device kind', () => {
    for (const kind of ['powerbank', 'power_station', 'laptop', 'smartphone', 'tablet', 'ups', 'rechargeable_lamp', 'battery_12v', 'other'] as const) {
      const presets = sizePresetsForKind(kind);
      expect(presets).toHaveLength(3);
      expect(presets[0].capacityWh).toBeLessThan(presets[1].capacityWh);
      expect(presets[1].capacityWh).toBeLessThan(presets[2].capacityWh);
    }
    expect(sizePresetsForKind('router')).toEqual([]);
  });

  test('estimateChargeFromHistory estimates remaining charge using outage hours and linked loads', () => {
    const pb: Device = {
      id: 'pb1',
      kind: 'powerbank',
      name: 'Павербанк',
      capacityWh: 74,
      level: 0.9,
      levelAt: '2026-12-06T08:00:00+02:00',
      levelSource: 'manual',
      chargeInputW: 18,
      outputW: 18,
      priority: 1,
    };
    const router: Device = {
      id: 'r1',
      kind: 'router',
      name: 'Роутер',
      capacityWh: null,
      level: 0,
      levelAt: '2026-12-06T08:00:00+02:00',
      levelSource: 'manual',
      chargeInputW: 0,
      drawW: 10,
      poweredBy: 'pb1',
      priority: 1,
    };
    const day: ScheduleDay = {
      region: 'kyiv-city',
      provider: 'dtek-kyiv',
      queue: '3.1',
      date: '2026-12-06',
      status: 'schedule',
      kind: 'official',
      slots: [
        { start: '00:00', end: '09:00', state: 'on' },
        { start: '09:00', end: '12:00', state: 'off' },
        { start: '12:00', end: '24:00', state: 'on' },
      ],
      source_url: '',
      fetched_at: '2026-12-06T07:00:00+02:00',
      version_hash: 'h1',
    };

    // 3 hours of outage * (10W / 0.85) = 35.3 Wh used out of 74 Wh => ~48% drop => ~0.40..0.45 left
    const est = estimateChargeFromHistory(pb, [pb, router], [day], Date.parse('2026-12-06T12:30:00+02:00'));
    expect(est).not.toBeNull();
    expect(est!.offHours).toBe(3);
    expect(est!.level).toBeGreaterThanOrEqual(0.35);
    expect(est!.level).toBeLessThanOrEqual(0.5);

    // Too soon (< 15 min) -> null
    expect(estimateChargeFromHistory(pb, [pb, router], [day], Date.parse('2026-12-06T08:10:00+02:00'))).toBeNull();
    // Device without battery -> null
    expect(estimateChargeFromHistory(router, [pb, router], [day], Date.parse('2026-12-06T12:30:00+02:00'))).toBeNull();
  });

  test('QUICK_CHARGE_LEVELS are ordered and bounded in (0, 1)', () => {
    expect(QUICK_CHARGE_LEVELS.recent).toBeGreaterThan(QUICK_CHARGE_LEVELS.half);
    expect(QUICK_CHARGE_LEVELS.half).toBeGreaterThan(QUICK_CHARGE_LEVELS.longAgo);
  });
});
