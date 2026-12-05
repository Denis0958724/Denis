// Copies the fields the app needs from server/data/device_catalog.json into
// app/src/features/devices/catalog.json (Metro cannot import files outside app/).
// Run from the project root: node app/scripts/sync-catalog.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const src = JSON.parse(readFileSync(join(root, 'server', 'data', 'device_catalog.json'), 'utf8'));

const items = (src.items ?? []).map((it) => ({
  id: it.id,
  brand: it.brand,
  model: it.model,
  type: it.type,
  // Same formula as mahToWh in presets.ts: 3.7 V nominal cell, one decimal.
  capacityWh:
    it.capacity_wh ?? (it.capacity_mah ? Math.round(((it.capacity_mah * 3.7) / 1000) * 10) / 10 : null),
  inputW: it.input_max_w ?? null,
  outputW: it.ac_output_w ?? it.output_max_w ?? null,
  leds: it.led_count ?? null,
}));

const out = join(root, 'app', 'src', 'features', 'devices', 'catalog.json');
writeFileSync(out, JSON.stringify({ items }, null, 1) + '\n', 'utf8');
console.log(`catalog: ${items.length} items -> ${out}`);
