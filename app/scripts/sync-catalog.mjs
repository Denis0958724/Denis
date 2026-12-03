// Copies the fields the app needs from server/data/device_catalog.json into
// app/src/features/devices/catalog.json (Metro cannot import files outside app/).
// Run from the project root: node app/scripts/sync-catalog.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const src = JSON.parse(readFileSync(join(root, 'server', 'data', 'device_catalog.json'), 'utf8'));

const items = (src.items ?? [])
  .filter((it) => it.id && it.type && (it.capacity_wh || it.capacity_mah))
  .map((it) => ({
    id: it.id,
    brand: it.brand,
    model: it.model,
    type: it.type,
    capacityWh: it.capacity_wh ?? Math.round(((it.capacity_mah ?? 0) * 3.7) / 1000),
    inputW: it.input_max_w ?? null,
    outputW: it.ac_output_w ?? it.output_max_w ?? null,
    leds: it.led_count ?? null,
  }));

const out = join(root, 'app', 'src', 'features', 'devices', 'catalog.json');
writeFileSync(out, JSON.stringify({ items }, null, 1) + '\n', 'utf8');
console.log(`catalog: ${items.length} items -> ${out}`);
