// WCAG contrast check for design/tokens.json. Run: node design/scripts/contrast.mjs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const tokens = JSON.parse(readFileSync(join(here, '..', 'tokens.json'), 'utf8'));

function luminance(hex) {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}

function ratio(a, b) {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

// [foreground, background, minimum ratio, usage]
const pairs = [
  ['text', 'bg', 4.5, 'body text on screen'],
  ['text', 'surface', 4.5, 'body text on card'],
  ['text', 'surface2', 4.5, 'text in input'],
  ['text2', 'bg', 4.5, 'secondary text'],
  ['text2', 'surface', 4.5, 'secondary text on card'],
  ['text2', 'surface2', 4.5, 'secondary text in input'],
  ['text3', 'bg', 3.0, 'hints, inactive (large or non-essential)'],
  ['text3', 'surface', 3.0, 'hints on card'],
  ['onPrimary', 'primary', 4.5, 'primary button label'],
  ['text', 'powerOnSoft', 4.5, 'text on power-on block'],
  ['text', 'powerOffSoft', 4.5, 'text on power-off block'],
  ['text2', 'powerOnSoft', 4.5, 'caption on power-on block'],
  ['text2', 'powerOffSoft', 4.5, 'caption on power-off block'],
  ['text', 'dangerSoft', 4.5, 'text on emergency banner'],
  ['text', 'warningSoft', 4.5, 'text on warning banner'],
  ['powerOn', 'bg', 3.0, 'day bar on-segment vs background (graphic)'],
  ['powerOff', 'bg', 3.0, 'day bar off-segment vs background (graphic)'],
  ['powerOn', 'surface', 3.0, 'day bar on-segment vs card (graphic)'],
  ['powerOff', 'surface', 3.0, 'day bar off-segment vs card (graphic)'],
  ['success', 'surface', 3.0, 'charge bar full (graphic)'],
  ['warning', 'surface', 3.0, 'charge bar low (graphic)'],
  ['danger', 'surface', 3.0, 'charge bar critical (graphic)'],
  ['danger', 'dangerSoft', 3.0, 'emergency icon on banner'],
  ['primary', 'bg', 3.0, 'active tab icon'],
  ['text2', 'surface', 3.0, 'inactive icon'],
];

let failed = 0;
for (const theme of ['light', 'dark']) {
  const c = tokens.color[theme];
  console.log(`\n${theme}`);
  for (const [fg, bg, min, usage] of pairs) {
    const r = ratio(c[fg], c[bg]);
    const ok = r >= min;
    if (!ok) failed += 1;
    console.log(`${ok ? 'ok  ' : 'FAIL'} ${r.toFixed(2).padStart(5)} >= ${min}  ${fg} on ${bg}  (${usage})`);
  }
}
console.log(failed ? `\n${failed} pair(s) below threshold` : '\nall pairs pass');
process.exit(failed ? 1 : 0);
