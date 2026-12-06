// Pure inference helpers for users who do not know exact device specs or current charge (T-149).
// Parses sticker/label text (Wh, mAh, Ah, W), fuzzy-matches the 62-item catalog (Latin & Cyrillic),
// provides approximate size tiers per kind, and estimates current charge from time/outage history.

import type { Device, DeviceKind, ScheduleDay } from '@/domain/types';
import { collectSlots } from '@/planner';

import { catalog, catalogName, KIND_DEFAULTS, mahToWh, type CatalogItem } from './presets';

export interface ParsedLabelSpecs {
  capacityWh?: number;
  capacityMah?: number;
  unit?: 'wh' | 'mah';
  powerW?: number;
  inferredKind?: DeviceKind;
}

export type SizeTier = 'small' | 'medium' | 'large';

export interface SizePreset {
  tier: SizeTier;
  capacityWh: number;
  /** Optional mAh display hint for power banks. */
  displayMah?: number;
  chargeInputW: number;
  outputW?: number;
  drawW?: number;
}

export interface ChargeHistoryEstimate {
  /** Clamped 0..1 level rounded to 5 % steps. */
  level: number;
  /** Hours of scheduled outage (off/maybe) elapsed since last reading. */
  offHours: number;
  /** Total wall-clock hours elapsed since last reading. */
  elapsedHours: number;
  /** Effective discharge load in watts (device + powered loads / efficiency). */
  loadW: number;
}

export type QuickChargeFreshness = 'recent' | 'half' | 'longAgo';

export const QUICK_CHARGE_LEVELS: Record<QuickChargeFreshness, number> = {
  recent: 0.9,
  half: 0.55,
  longAgo: 0.3,
};

const BRAND_TRANSLIT: readonly [RegExp, string][] = [
  [/екофлоу|экофлоу/gi, 'ecoflow'],
  [/блюетт[іи]|блюет[іи]|блуетт[іи]/gi, 'bluetti'],
  [/анкер/gi, 'anker'],
  [/сяом[іи]|ксяом[іи]|шаом[іи]/gi, 'xiaomi'],
  [/редм[іи]/gi, 'redmi'],
  [/басеус|бейсеус/gi, 'baseus'],
  [/джекер[іи]|жакер[іи]/gi, 'jackery'],
  [/югр[іи]н|угр[іи]н/gi, 'ugreen'],
  [/тп[\s-]?л[іи]нк/gi, 'tp-link'],
  [/арчер/gi, 'archer'],
  [/лодж[іи]к[\s-]?пауер|лодж[іи]кпауер/gi, 'logicpower'],
  [/р[іи]вер/gi, 'river'],
  [/дельта/gi, 'delta'],
  [/павербанк|повербанк/gi, 'powerbank'],
  [/роутер|маршрутизатор/gi, 'router'],
  [/ноутбук/gi, 'laptop'],
  [/дбж|ибп|безпереб[іи]йник/gi, 'ups'],
  [/л[іи]хтар|фонар/gi, 'lamp'],
  [/акумулятор|акб/gi, 'battery'],
];

function normalizeSearchText(raw: string): string {
  let s = raw.toLowerCase();
  for (const [re, rep] of BRAND_TRANSLIT) {
    s = s.replace(re, rep);
  }
  return s;
}

function tokenize(raw: string): string[] {
  const norm = normalizeSearchText(raw);
  const parts = norm.match(/[a-zа-яіїєґ0-9]+/gi) ?? [];
  return parts.filter((p) => p.length >= 2);
}

function parseFloatLoose(s: string): number {
  return parseFloat(s.replace(/\s+/g, '').replace(',', '.'));
}

function round1(n: number): number {
  return Math.round(n * 10) / 10;
}

/**
 * Extracts capacity (Wh, mAh, Ah@V) and power (W) from free-form device name or sticker text.
 * Supports Latin and Ukrainian/Russian unit notations (Wh / Вт·год / Втч, mAh / мА·год / мАг, W / Вт).
 */
export function parseDeviceLabel(text: string, kindHint?: DeviceKind): ParsedLabelSpecs {
  const trimmed = text.trim();
  if (!trimmed) return {};
  const result: ParsedLabelSpecs = {};
  const norm = normalizeSearchText(trimmed);

  // 1. Infer device kind if clearly indicated in text
  if (/\b(ecoflow|bluetti|jackery|solix|river|delta|ac50b|eb3a|ac180|ac70|ac60|eb70)\b/i.test(norm)) {
    result.inferredKind = 'power_station';
  } else if (/\b(archer|tp-link|router|ax10|ax12|ax23|ax53|ax55|c54|c24)\b/i.test(norm)) {
    result.inferredKind = 'router';
  } else if (/\b(ups|850va|1500va|lpm-psw)\b/i.test(norm)) {
    result.inferredKind = 'ups';
  } else if (
    /\b(lifepo4|agm|12v|12\.8v)\b/i.test(norm) &&
    /(?:^|[^a-zа-яіїєґ])(ah|а[·.\s-]*год|ач|аг|battery)(?![a-zа-яіїєґ])/i.test(norm)
  ) {
    result.inferredKind = 'battery_12v';
  } else if (/\b(powerbank|powercore|power\s*bank|adaman|amblight|nexode|redmi)\b/i.test(norm)) {
    result.inferredKind = 'powerbank';
  }

  // 2. Wh (explicit Watt-hours)
  const whMatch = trimmed.match(/(\d+(?:[.,]\d+)?)\s*(?:wh|вт[·.\s-]*год|втч|вт[·.\s-]*ч)(?![a-zа-яіїєґ])/i);
  if (whMatch) {
    const wh = parseFloatLoose(whMatch[1]);
    if (Number.isFinite(wh) && wh >= 1 && wh <= 20_000) {
      result.capacityWh = round1(wh);
      result.unit = 'wh';
    }
  }

  // 3. mAh (milliamp-hours -> converted at 3.7 V nominal Li-ion cell voltage)
  const mahMatch = trimmed.match(/(\d{1,3}(?:[\s,]\d{3})+|\d{3,6})\s*(?:mah|ма[·.\s-]*год|маг|мач|ма[·.\s-]*ч)(?![a-zа-яіїєґ])/i);
  if (mahMatch) {
    const mah = parseFloatLoose(mahMatch[1].replace(/,/g, ''));
    if (Number.isFinite(mah) && mah >= 500 && mah <= 200_000) {
      result.capacityMah = Math.round(mah);
      if (result.capacityWh === undefined) {
        result.capacityWh = mahToWh(result.capacityMah);
        result.unit = 'mah';
      }
      if (
        result.inferredKind === undefined &&
        result.capacityMah >= 8_000 &&
        !/(?:^|[^a-zа-яіїєґ])(tablet|ipad|tab|phone|iphone|smartphone|планшет|телефон|смартфон)(?![a-zа-яіїєґ])/i.test(norm)
      ) {
        result.inferredKind = 'powerbank';
      }
    }
  } else if (result.capacityWh === undefined && (kindHint === 'powerbank' || result.inferredKind === 'powerbank')) {
    // Shorthand like "PowerCore 20K" or "Anker 10K"
    const kMatch = trimmed.match(/(?:^|\s|\()([1-5]\d)\s*k(?:\s|\)|$)/i);
    if (kMatch) {
      const mah = Number(kMatch[1]) * 1000;
      result.capacityMah = mah;
      result.capacityWh = mahToWh(mah);
      result.unit = 'mah';
    }
  }

  // 4. Ah (amp-hours, typical for 12 V batteries and UPS)
  if (result.capacityWh === undefined) {
    const ahMatch = trimmed.match(/(\d+(?:[.,]\d+)?)\s*(?:ah|а[·.\s-]*год|аг|ач|а[·.\s-]*ч)(?![a-zа-яіїєґ])/i);
    if (ahMatch) {
      const ah = parseFloatLoose(ahMatch[1]);
      if (Number.isFinite(ah) && ah >= 1 && ah <= 1000) {
        const voltMatch = trimmed.match(/(\d+(?:[.,]\d+)?)\s*(?:v|в)(?![a-zа-яіїєґ])/i);
        const parsedV = voltMatch ? parseFloatLoose(voltMatch[1]) : NaN;
        const volts =
          Number.isFinite(parsedV) && parsedV >= 3 && parsedV <= 60
            ? parsedV
            : /lifepo4/i.test(norm)
              ? 12.8
              : 12;
        const wh = round1(ah * volts);
        if (wh >= 1 && wh <= 20_000) {
          result.capacityWh = wh;
          result.unit = 'wh';
        }
      }
    }
  }

  // 5. Power in Watts (explicit W / Вт, never matching Wh / Вт·год)
  const wMatches = [...trimmed.matchAll(/(\d+(?:[.,]\d+)?)\s*(?:w|вт)(?!\s*(?:h|·?год|ч|·?ч)|[a-zа-яіїєґ])/gi)];
  if (wMatches.length > 0) {
    const watts = wMatches
      .map((m) => parseFloatLoose(m[1]))
      .filter((w) => Number.isFinite(w) && w >= 2 && w <= 5000);
    if (watts.length > 0) {
      result.powerW = round1(watts[0]);
    }
  }

  return result;
}

/**
 * Fuzzy-matches free-form name or sticker text against the bundled 62-model catalog.
 * Returns up to `limit` best matches (empty array when query is too short or nothing matches well).
 */
export function matchCatalog(
  query: string,
  kind?: DeviceKind,
  items: readonly CatalogItem[] = catalog,
  limit = 3,
): CatalogItem[] {
  const qTokens = tokenize(query);
  if (qTokens.length === 0) return [];
  const normQuery = normalizeSearchText(query).trim();
  if (normQuery.length < 2) return [];

  const scored: { item: CatalogItem; score: number }[] = [];

  for (const item of items) {
    const full = normalizeSearchText(`${item.brand} ${item.model} ${item.id}`);
    const itemTokens = new Set(tokenize(full));
    let score = 0;
    let matchedTokens = 0;

    for (const qt of qTokens) {
      if (itemTokens.has(qt)) {
        matchedTokens += 1;
        // Model codes (contain digits, e.g. ac50b, eb3a, 325, a1263, ax55) are highly specific
        const hasDigit = /\d/.test(qt);
        score += hasDigit ? 5 : 3;
      } else if (qt.length >= 3 && full.includes(qt)) {
        matchedTokens += 1;
        score += 2;
      }
    }

    if (matchedTokens === 0) continue;
    // Require either >= 2 matching tokens, a distinctive model code token, or a brand/model substring >= 4 chars
    const hasSpecificHit = qTokens.some((qt) => /\d/.test(qt) && (itemTokens.has(qt) || (qt.length >= 3 && full.includes(qt))));
    const brandExact = item.brand && normQuery.includes(normalizeSearchText(item.brand));
    if (matchedTokens < 2 && !hasSpecificHit && !(brandExact && normQuery.length >= 4)) continue;

    if (kind && item.type === kind) score += 1.5;
    // Slight preference for tighter full-name match when scores tie
    const display = normalizeSearchText(catalogName(item));
    if (display.includes(normQuery)) score += 2;

    scored.push({ item, score });
  }

  scored.sort((a, b) => b.score - a.score || catalogName(a.item).localeCompare(catalogName(b.item)));
  return scored.slice(0, limit).map((s) => s.item);
}

/** Human-friendly approximate size tiers for users who do not know Wh or W. */
const SIZE_PRESETS: Record<DeviceKind, readonly SizePreset[]> = {
  powerbank: [
    { tier: 'small', capacityWh: 37, displayMah: 10_000, chargeInputW: 18, outputW: 18 },
    { tier: 'medium', capacityWh: 74, displayMah: 20_000, chargeInputW: 22.5, outputW: 22.5 },
    { tier: 'large', capacityWh: 111, displayMah: 30_000, chargeInputW: 65, outputW: 65 },
  ],
  power_station: [
    { tier: 'small', capacityWh: 256, chargeInputW: 250, outputW: 300 },
    { tier: 'medium', capacityWh: 512, chargeInputW: 500, outputW: 600 },
    { tier: 'large', capacityWh: 1024, chargeInputW: 1000, outputW: 1800 },
  ],
  laptop: [
    { tier: 'small', capacityWh: 45, chargeInputW: 45, drawW: 20 },
    { tier: 'medium', capacityWh: 60, chargeInputW: 65, drawW: 30 },
    { tier: 'large', capacityWh: 85, chargeInputW: 100, drawW: 45 },
  ],
  smartphone: [
    { tier: 'small', capacityWh: 15, chargeInputW: 18, drawW: 2 },
    { tier: 'medium', capacityWh: 19, chargeInputW: 25, drawW: 2.5 },
    { tier: 'large', capacityWh: 23, chargeInputW: 45, drawW: 3 },
  ],
  tablet: [
    { tier: 'small', capacityWh: 24, chargeInputW: 18, drawW: 4 },
    { tier: 'medium', capacityWh: 32, chargeInputW: 20, drawW: 5 },
    { tier: 'large', capacityWh: 42, chargeInputW: 30, drawW: 7 },
  ],
  router: [],
  ups: [
    { tier: 'small', capacityWh: 84, chargeInputW: 15, outputW: 360 },
    { tier: 'medium', capacityWh: 168, chargeInputW: 30, outputW: 600 },
    { tier: 'large', capacityWh: 300, chargeInputW: 60, outputW: 1000 },
  ],
  rechargeable_lamp: [
    { tier: 'small', capacityWh: 8, chargeInputW: 5, drawW: 2 },
    { tier: 'medium', capacityWh: 15, chargeInputW: 10, drawW: 3 },
    { tier: 'large', capacityWh: 30, chargeInputW: 15, drawW: 5 },
  ],
  battery_12v: [
    { tier: 'small', capacityWh: 115, chargeInputW: 25, outputW: 150 },
    { tier: 'medium', capacityWh: 600, chargeInputW: 120, outputW: 300 },
    { tier: 'large', capacityWh: 1280, chargeInputW: 240, outputW: 1000 },
  ],
  other: [
    { tier: 'small', capacityWh: 15, chargeInputW: 10, drawW: 3 },
    { tier: 'medium', capacityWh: 35, chargeInputW: 15, drawW: 6 },
    { tier: 'large', capacityWh: 80, chargeInputW: 30, drawW: 12 },
  ],
};

export function sizePresetsForKind(kind: DeviceKind): readonly SizePreset[] {
  return SIZE_PRESETS[kind];
}

function dischargeEfficiency(kind: DeviceKind): number {
  if (kind === 'power_station' || kind === 'ups' || kind === 'battery_12v') return 0.85;
  if (kind === 'powerbank') return 0.85;
  return 1;
}

/**
 * Estimates current charge of an existing device from its last known level, timestamp,
 * scheduled outage windows (off/maybe) between levelAt and nowMs, and its draw + powered loads.
 * Returns null if the device has no battery, timestamp is invalid, or less than 15 min passed.
 */
export function estimateChargeFromHistory(
  device: Device,
  allDevices: readonly Device[],
  scheduleDays: ScheduleDay[],
  nowMs: number,
): ChargeHistoryEstimate | null {
  if (!device.capacityWh || device.capacityWh <= 0) return null;
  const fromMs = Date.parse(device.levelAt);
  if (!Number.isFinite(fromMs) || nowMs <= fromMs) return null;

  const elapsedHours = (nowMs - fromMs) / 3_600_000;
  if (elapsedHours < 0.25) return null;

  const capScale = device.personal?.capacityScale ?? 1;
  const effectiveCapWh = Math.max(1, device.capacityWh * capScale);
  const ownDraw = device.personal?.drawW ?? device.drawW ?? KIND_DEFAULTS[device.kind].drawW ?? 0;
  const childDraw = allDevices
    .filter((d) => d.poweredBy === device.id)
    .reduce((sum, d) => sum + (d.personal?.drawW ?? d.drawW ?? KIND_DEFAULTS[d.kind].drawW ?? 0), 0);
  const rawLoadW = ownDraw + childDraw;
  // If a storage device has no linked children yet, assume a conservative small standby/typical draw
  const effectiveLoadW = rawLoadW > 0 ? rawLoadW / dischargeEfficiency(device.kind) : 5;

  // Compute scheduled off/maybe hours overlapping [fromMs, nowMs]
  const slots = collectSlots(scheduleDays);
  let coveredMs = 0;
  let offMs = 0;
  for (const s of slots) {
    const lo = Math.max(fromMs, s.start);
    const hi = Math.min(nowMs, s.end);
    if (hi > lo) {
      coveredMs += hi - lo;
      if (s.state === 'off' || s.state === 'maybe') {
        offMs += hi - lo;
      }
    }
  }

  // If schedule covers at least half the interval, use scheduled outage hours; otherwise assume conservative 35% off-grid share
  const offHours = coveredMs >= (nowMs - fromMs) * 0.5 ? offMs / 3_600_000 : elapsedHours * 0.35;
  const energyUsedWh = offHours * effectiveLoadW;
  const rawLevel = device.level - energyUsedWh / effectiveCapWh;
  const clamped = Math.min(1, Math.max(0.05, rawLevel));
  const rounded = Math.round(clamped * 20) / 20;

  return {
    level: rounded,
    offHours: round1(offHours),
    elapsedHours: round1(elapsedHours),
    loadW: round1(effectiveLoadW),
  };
}
