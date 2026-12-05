import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { catalog, catalogFor, mahToWh } from '../presets';

interface ServerItem {
  id: string;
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
      const capacityWh =
        item.capacity_wh ?? (item.capacity_mah === null ? null : mahToWh(item.capacity_mah));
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

  it('covers the five catalog types and catalogFor returns each of them', () => {
    expect(new Set(catalog.map((c) => c.type))).toEqual(
      new Set(['powerbank', 'power_station', 'router', 'ups', 'battery_12v']),
    );
    for (const kind of ['powerbank', 'power_station', 'router', 'ups', 'battery_12v'] as const) {
      expect(catalogFor(kind).length).toBeGreaterThan(0);
    }
  });
});
