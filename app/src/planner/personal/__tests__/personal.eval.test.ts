// Simulated evaluation of personal_energy. The numbers are printed and checked; they go into docs/models/personal_energy.md.
// Synthetic users only: this is a test of the estimator under stated assumptions, not a measurement on real batteries.
import { device } from '../../testing/builders';
import { estimatePersonal } from '../estimate';
import type { EnergySample } from '../estimate';

const NOW = Date.parse('2026-12-05T13:00:00+02:00');
const DAY = 86_400_000;

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gauss(rand: () => number): number {
  const u = Math.max(rand(), 1e-12);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rand());
}

const station = device({ id: 'u', name: 'U', kind: 'power_station', capacityWh: 100, level: 1, chargeInputW: 100, priority: 2 });
const LOAD_W = 10;
const ETA = 0.85;

interface Trial {
  trueScale: number;
  samples: EnergySample[];
}

function makeTrial(rand: () => number, count: number): Trial {
  const trueScale = Math.min(1.3, Math.max(0.35, Math.exp(Math.log(0.75) + 0.2 * gauss(rand))));
  const samples: EnergySample[] = [];
  for (let i = 0; i < count; i++) {
    const led = rand() < 0.5;
    const drop = 0.25 + rand() * 0.35;
    const start = 0.8 + rand() * 0.2;
    const hours = ((drop * 100) / (LOAD_W / ETA)) * trueScale * Math.exp(0.08 * gauss(rand));
    const read = (level: number): number => {
      if (led) return Math.min(1, Math.max(0, (Math.floor(level * 4 - 1e-9) + 0.5) / 4));
      return Math.min(1, Math.max(0, level + 0.02 * gauss(rand)));
    };
    const to = NOW - i * DAY * 2;
    const fromLevel = read(start);
    const toLevel = read(start - drop);
    samples.push({
      deviceId: 'u',
      kind: 'discharge',
      fromAt: new Date(to - hours * 3_600_000).toISOString(),
      toAt: new Date(to).toISOString(),
      fromLevel,
      toLevel,
      loadW: LOAD_W,
      levelError: led ? 0.12 : 0.03,
    });
  }
  return { trueScale, samples };
}

function percentile(values: number[], p: number): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];
}

test('the forecast error falls as readings accumulate', () => {
  const rand = mulberry32(20261203);
  const trials = Array.from({ length: 400 }, () => makeTrial(rand, 12));
  const rows: string[] = ['readings | median error | p90 error | mean reported sigma'];
  const median: Record<number, number> = {};
  const p90: Record<number, number> = {};
  for (const k of [0, 1, 2, 3, 5, 8, 12]) {
    const errors: number[] = [];
    const sigmas: number[] = [];
    for (const trial of trials) {
      const estimate = estimatePersonal(station, trial.samples.slice(0, k), NOW);
      errors.push(Math.abs(estimate.capacityScale - trial.trueScale) / trial.trueScale);
      sigmas.push(estimate.sigma);
    }
    median[k] = percentile(errors, 0.5);
    p90[k] = percentile(errors, 0.9);
    rows.push(`${String(k).padStart(8)} | ${(median[k] * 100).toFixed(1).padStart(9)} % | ${(p90[k] * 100).toFixed(1).padStart(7)} % | ${(sigmas.reduce((a, b) => a + b, 0) / sigmas.length).toFixed(3)}`);
  }
  console.log(rows.join('\n'));
  expect(median[8]).toBeLessThan(median[0] / 2);
  expect(p90[8]).toBeLessThan(p90[0]);
  expect(median[12]).toBeLessThanOrEqual(median[3]);
});

test('the reported sigma is honest: about two thirds of true errors fall inside it', () => {
  const rand = mulberry32(7);
  const trials = Array.from({ length: 400 }, () => makeTrial(rand, 6));
  let inside = 0;
  for (const trial of trials) {
    const estimate = estimatePersonal(station, trial.samples, NOW);
    const relative = Math.abs(Math.log(estimate.capacityScale / trial.trueScale));
    if (relative <= estimate.sigma) inside++;
  }
  const share = inside / trials.length;
  console.log(`coverage of one sigma after 6 readings: ${(share * 100).toFixed(1)} %`);
  expect(share).toBeGreaterThan(0.5);
  expect(share).toBeLessThan(0.9);
});
