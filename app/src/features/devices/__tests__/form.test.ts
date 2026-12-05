import { applyCatalog, formForKind, formFromDevice, parseNumber, switchKind, switchUnit, toDevice, validate } from '../form';
import { catalog, catalogName, mahToWh, whToMah } from '../presets';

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

  it('does not keep the previous model capacity under a model that has none', () => {
    const lifepo = catalog.find((c) => c.id === 'logicpower-lp-lifepo4-12-8v-100ah-smart-bt');
    const agm = catalog.find((c) => c.id === 'logicpower-lpm-agm-12v-9ah');
    expect(lifepo?.capacityWh).toBe(1280);
    expect(agm?.capacityWh).toBeNull();
    if (!lifepo || !agm) return;
    const first = applyCatalog(formForKind('battery_12v'), lifepo);
    expect(first.capacity).toBe('1280');
    const second = applyCatalog(first, agm);
    // Back to the typical value of the kind, not 1280 Wh shown under the AGM name.
    expect(second.capacity).toBe('600');
    expect(second.name).toBe(catalogName(agm));
    // A capacity the user typed stays when the model has none.
    const typed = applyCatalog({ ...first, capacity: '110' }, agm);
    expect(typed.capacity).toBe('110');
  });

  it('a new device type drops the picked model name but keeps a typed one', () => {
    const agm = catalog.find((c) => c.id === 'logicpower-lpm-agm-12v-9ah');
    if (!agm) throw new Error('catalog entry missing');
    const picked = applyCatalog(formForKind('battery_12v'), agm);
    const asUps = switchKind(picked, 'ups');
    expect(asUps).toMatchObject({ kind: 'ups', name: '', capacity: '84' });
    expect(asUps.catalogId).toBeUndefined();
    const typed = switchKind({ ...picked, name: 'Гаражний акумулятор' }, 'ups');
    expect(typed.name).toBe('Гаражний акумулятор');
  });

  it('names a model without doubling the brand', () => {
    expect(catalogName({ brand: 'Anker', model: 'Anker 325 Power Bank (PowerCore 20K)' })).toBe(
      'Anker 325 Power Bank (PowerCore 20K)',
    );
    expect(catalogName({ brand: 'Xiaomi', model: '20000 mAh Redmi Fast Charge Power Bank' })).toBe(
      'Xiaomi 20000 mAh Redmi Fast Charge Power Bank',
    );
    expect(catalogName({ brand: 'UGREEN', model: 'UGREENX 100' })).toBe('UGREEN UGREENX 100');
    for (const c of catalog) {
      expect(catalogName(c).toLowerCase().startsWith(`${c.brand.toLowerCase()} ${c.brand.toLowerCase()} `)).toBe(false);
    }
  });

  it('validates capacity and draw', () => {
    expect(validate({ ...formForKind('powerbank'), capacity: '' }).capacity).toBe('device.errors.capacity');
    expect(validate({ ...formForKind('powerbank'), capacity: '99999' }).capacity).toBe('device.errors.capacityTooBig');
    expect(validate({ ...formForKind('router'), drawW: '-1' }).drawW).toBe('device.errors.positive');
    expect(validate(formForKind('laptop'))).toEqual({});
  });
});
