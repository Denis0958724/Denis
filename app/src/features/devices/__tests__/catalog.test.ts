import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { catalog, catalogFor, mahToWh } from '../presets';

interface ServerItem {
  id: string;
  type: string;
  capacity_wh: number | null;
  capacity_mah: number | null;
  input_max_w: number | null;
  output_max_w: number | null;
  ac_output_w: number | null;
  led_count: number | null;
}

const server = JSON.parse(
  readFileSync(join(__dirname, '../../../../..', 'server', 'data', 'device_catalog.json'), 'utf8'),
) as { items: ServerItem[] };

describe('device catalog snapshot', () => {
  it('has every server entry with the same ids and order', () => {
    expect(catalog.map((c) => c.id)).toEqual(server.items.map((i) => i.id));
  });

  it('maps capacityWh, inputW, outputW and leds from the server fields', () => {
    for (const item of server.items) {
      const app = catalog.find((c) => c.id === item.id);
      expect(app).toBeDefined();
      // mAh is converted only for power banks; other types without capacity_wh stay empty.
      const capacityWh =
        item.capacity_wh ??
        (item.type === 'powerbank' && item.capacity_mah !== null ? mahToWh(item.capacity_mah) : null);
      expect({ id: item.id, capacityWh: app?.capacityWh }).toEqual({ id: item.id, capacityWh });
      expect({ id: item.id, inputW: app?.inputW }).toEqual({ id: item.id, inputW: item.input_max_w ?? null });
      expect({ id: item.id, outputW: app?.outputW }).toEqual({
        id: item.id,
        outputW: item.ac_output_w ?? item.output_max_w ?? null,
      });
      expect({ id: item.id, leds: app?.leds }).toEqual({ id: item.id, leds: item.led_count ?? null });
    }
  });

  it('keeps the previous values of the three old presets', () => {
    const byId = (id: string) => catalog.find((c) => c.id === id);
    expect(byId('anker-powercore-10000-a1263')?.outputW).toBe(12);
    expect(byId('ecoflow-river-2')?.outputW).toBe(300);
    expect(byId('jackery-explorer-300-plus')?.outputW).toBe(300);
  });

  it('leaves lead 12 V batteries and UPS without a capacity when the server has none', () => {
    // Their usable energy depends on the discharge current, so nominal 12 V x Ah is not shown as a
    // capacity; the user enters it (T-103 review). Converted at 3.7 V they would read about 30 Wh.
    const byId = (id: string) => catalog.find((c) => c.id === id);
    for (const id of [
      'logicpower-lpm-agm-12v-9ah',
      'logicpower-istochnik-bespereboynogo-pitaniya-ibp-lp-850va-510vt',
      'logicpower-istochnik-bespereboynogo-pitaniya-ibp-lp-850va-6ps-595vt',
      'logicpower-istochnik-bespereboynogo-pitaniya-ibp-lp-ul850va-8ps-480vt',
    ]) {
      expect({ id, capacityWh: byId(id)?.capacityWh }).toEqual({ id, capacityWh: null });
    }
    // A LiFePO4 battery with a published Wh keeps it, and a power bank still converts its mAh.
    expect(byId('logicpower-lp-lifepo4-12-8v-100ah-smart-bt')?.capacityWh).toBe(1280);
    expect(byId('anker-325-powercore-20k')?.capacityWh).toBe(74);
    const derived = server.items.filter((i) => i.capacity_wh === null && i.capacity_mah !== null);
    expect(derived.filter((i) => byId(i.id)?.capacityWh !== null).every((i) => i.type === 'powerbank')).toBe(true);
  });

  it('covers the five catalog types and catalogFor returns each of them', () => {
    expect(new Set(catalog.map((c) => c.type))).toEqual(
      new Set(['powerbank', 'power_station', 'router', 'ups', 'battery_12v']),
    );
    for (const kind of ['powerbank', 'power_station', 'router', 'ups', 'battery_12v'] as const) {
      expect(catalogFor(kind).length).toBeGreaterThan(0);
    }
  });
});
