import { applyCatalog, formForKind, formFromDevice, parseNumber, switchUnit, toDevice, validate } from '../form';
import { mahToWh, whToMah } from '../presets';

const NOW = '2026-12-05T13:00:00+02:00';

describe('device form', () => {
  it('parses numbers with a comma', () => {
    expect(parseNumber('12,5')).toBe(12.5);
    expect(parseNumber('10 000')).toBe(10000);
    expect(parseNumber('abc')).toBeNull();
  });

  it('converts mAh and Wh at 3.7 V', () => {
    expect(mahToWh(10000)).toBe(37);
    expect(whToMah(37)).toBe(10000);
    const f = switchUnit({ ...formForKind('powerbank'), capacity: '37' }, 'mah');
    expect(f.capacity).toBe('10000');
    expect(switchUnit(f, 'wh').capacity).toBe('37');
  });

  it('a router has no battery by default and keeps its draw', () => {
    const f = formForKind('router');
    expect(f.hasBattery).toBe(false);
    const d = toDevice({ ...f, poweredBy: 'st1' }, 'rt1', 'Роутер', NOW);
    expect(d).toMatchObject({ capacityWh: null, level: 0, chargeInputW: 0, drawW: 10, poweredBy: 'st1', priority: 1 });
  });

  it('builds a device in Wh from mAh input', () => {
    const f = { ...formForKind('powerbank'), capacity: '20000', unit: 'mah' as const, level: 0.75, name: ' ' };
    const d = toDevice(f, 'pb1', 'Павербанк', NOW);
    expect(d).toMatchObject({ name: 'Павербанк', capacityWh: 74, level: 0.75, levelAt: NOW, levelSource: 'manual' });
  });

  it('keeps levelAt when the level did not change', () => {
    const prev = toDevice({ ...formForKind('power_station'), level: 0.4 }, 'st1', 'Станція', '2026-12-05T08:00:00+02:00');
    const again = toDevice({ ...formFromDevice(prev), name: 'EcoFlow' }, 'st1', 'Станція', NOW, prev);
    expect(again.levelAt).toBe('2026-12-05T08:00:00+02:00');
    const changed = toDevice({ ...formFromDevice(prev), level: 0.9 }, 'st1', 'Станція', NOW, prev);
    expect(changed.levelAt).toBe(NOW);
  });

  it('applies a catalog entry', () => {
    const f = applyCatalog(formForKind('power_station'), {
      id: 'ecoflow-river-2',
      brand: 'EcoFlow',
      model: 'RIVER 2',
      type: 'power_station',
      capacityWh: 256,
      inputW: null,
      outputW: 300,
      leds: null,
    });
    expect(f).toMatchObject({ name: 'EcoFlow RIVER 2', capacity: '256', outputW: '300', catalogId: 'ecoflow-river-2' });
  });

  it('does not write a null capacity from the catalog', () => {
    const f = applyCatalog({ ...formForKind('ups'), capacity: '84' }, {
      id: 'logicpower-lp-850va-510vt',
      brand: 'LogicPower',
      model: 'LP 850VA',
      type: 'ups',
      capacityWh: null,
      inputW: 12,
      outputW: 510,
      leds: null,
    });
    expect(f).toMatchObject({ hasBattery: true, capacity: '84', outputW: '510', catalogId: 'logicpower-lp-850va-510vt' });
    expect(f.capacity).not.toBe('null');
  });

  it('validates capacity and draw', () => {
    expect(validate({ ...formForKind('powerbank'), capacity: '' }).capacity).toBe('device.errors.capacity');
    expect(validate({ ...formForKind('powerbank'), capacity: '99999' }).capacity).toBe('device.errors.capacityTooBig');
    expect(validate({ ...formForKind('router'), drawW: '-1' }).drawW).toBe('device.errors.positive');
    expect(validate(formForKind('laptop'))).toEqual({});
  });
});
