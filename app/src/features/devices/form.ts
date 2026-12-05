import type { Device, DeviceKind, LevelSource, Priority } from '@/domain/types';

import { catalog, catalogName, KIND_DEFAULTS, mahToWh, whToMah, type CatalogItem } from './presets';

export type CapacityUnit = 'wh' | 'mah';

export interface DeviceForm {
  kind: DeviceKind;
  name: string;
  hasBattery: boolean;
  capacity: string;
  unit: CapacityUnit;
  level: number;
  levelSource: LevelSource;
  drawW: string;
  chargeInputW: string;
  outputW: string;
  poweredBy: string | null;
  priority: Priority;
  catalogId?: string;
}

export function parseNumber(s: string): number | null {
  const v = parseFloat(s.replace(',', '.').replace(/\s/g, ''));
  return Number.isFinite(v) ? v : null;
}

function str(n: number | null | undefined): string {
  return n === null || n === undefined ? '' : String(n);
}

export function formForKind(kind: DeviceKind, prev?: Partial<DeviceForm>): DeviceForm {
  const d = KIND_DEFAULTS[kind];
  return {
    kind,
    name: prev?.name ?? '',
    hasBattery: d.capacityWh !== null,
    capacity: str(d.capacityWh),
    unit: 'wh',
    level: prev?.level ?? 0.5,
    levelSource: prev?.levelSource ?? 'manual',
    drawW: str(d.drawW),
    chargeInputW: str(d.chargeInputW || null),
    outputW: str(d.outputW),
    poweredBy: prev?.poweredBy ?? null,
    priority: d.priority,
  };
}

export function formFromDevice(device: Device): DeviceForm {
  return {
    kind: device.kind,
    name: device.name,
    hasBattery: (device.capacityWh ?? 0) > 0,
    capacity: str(device.capacityWh),
    unit: 'wh',
    level: device.level,
    levelSource: device.levelSource,
    drawW: str(device.drawW),
    chargeInputW: str(device.chargeInputW || null),
    outputW: str(device.outputW),
    poweredBy: device.poweredBy ?? null,
    priority: device.priority,
    catalogId: device.catalogId,
  };
}

/**
 * A new device type keeps what the user typed (name, level, what powers it) but not the picked
 * model: a model name from the previous type would otherwise stay on a device of another type.
 */
export function switchKind(form: DeviceForm, kind: DeviceKind): DeviceForm {
  const picked = form.catalogId ? catalog.find((c) => c.id === form.catalogId) : undefined;
  const name = picked && form.name === catalogName(picked) ? '' : form.name;
  return formForKind(kind, { name, level: form.level, levelSource: form.levelSource, poweredBy: form.poweredBy });
}

export function applyCatalog(form: DeviceForm, item: CatalogItem): DeviceForm {
  // A model without a published capacity (lead 12 V batteries, some UPS) leaves the field as it is,
  // unless the value there came from the previously picked model: then it falls back to the typical
  // value of the kind, so one model's capacity is never shown under another model's name.
  const prev = form.catalogId ? catalog.find((c) => c.id === form.catalogId) : undefined;
  const prevCapacity = prev?.capacityWh ?? null;
  const capacity =
    item.capacityWh !== null
      ? { hasBattery: true, capacity: String(item.capacityWh), unit: 'wh' as const }
      : prevCapacity !== null && form.unit === 'wh' && parseNumber(form.capacity) === prevCapacity
        ? { capacity: str(KIND_DEFAULTS[item.type].capacityWh) }
        : {};
  const prevName = prev ? catalogName(prev) : null;
  return {
    ...form,
    name: form.name.trim() && form.name !== prevName ? form.name : catalogName(item),
    ...capacity,
    chargeInputW: item.inputW ? String(item.inputW) : form.chargeInputW,
    outputW: item.outputW ? String(item.outputW) : form.outputW,
    catalogId: item.id,
  };
}

export function switchUnit(form: DeviceForm, unit: CapacityUnit): DeviceForm {
  if (unit === form.unit) return form;
  const v = parseNumber(form.capacity);
  if (v === null) return { ...form, unit };
  return { ...form, unit, capacity: String(unit === 'mah' ? whToMah(v) : mahToWh(v)) };
}

export type FormErrors = Partial<Record<'name' | 'capacity' | 'drawW' | 'chargeInputW', string>>;

/** Error values are i18n keys. */
export function validate(form: DeviceForm): FormErrors {
  const errors: FormErrors = {};
  if (form.hasBattery) {
    const c = parseNumber(form.capacity);
    if (c === null || c <= 0) errors.capacity = 'device.errors.capacity';
    else if ((form.unit === 'wh' ? c : mahToWh(c)) > 10_000) errors.capacity = 'device.errors.capacityTooBig';
    const ci = parseNumber(form.chargeInputW);
    if (form.chargeInputW.trim() && (ci === null || ci <= 0)) errors.chargeInputW = 'device.errors.positive';
  }
  if (form.drawW.trim()) {
    const dw = parseNumber(form.drawW);
    if (dw === null || dw < 0) errors.drawW = 'device.errors.positive';
  }
  return errors;
}

export function toDevice(form: DeviceForm, id: string, fallbackName: string, nowIso: string, prev?: Device): Device {
  const d = KIND_DEFAULTS[form.kind];
  const cap = form.hasBattery ? parseNumber(form.capacity) : null;
  const capacityWh = cap === null ? null : form.unit === 'wh' ? cap : mahToWh(cap);
  const drawW = parseNumber(form.drawW);
  const outputW = parseNumber(form.outputW);
  const levelChanged = !prev || Math.abs(prev.level - form.level) > 1e-9 || prev.levelSource !== form.levelSource;
  return {
    id,
    kind: form.kind,
    name: form.name.trim() || fallbackName,
    catalogId: form.catalogId,
    capacityWh,
    level: capacityWh ? form.level : 0,
    levelAt: levelChanged ? nowIso : prev.levelAt,
    levelSource: levelChanged ? form.levelSource : prev.levelSource,
    chargeInputW: capacityWh ? (parseNumber(form.chargeInputW) ?? d.chargeInputW) : 0,
    outputW: outputW ?? undefined,
    drawW: drawW ?? undefined,
    poweredBy: form.poweredBy,
    priority: form.priority,
    personal: prev?.personal,
  };
}
