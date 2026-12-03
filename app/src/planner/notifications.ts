import type { Device, Plan, ReasonParams, ScheduleDay } from '../domain/types';
import { buildTimeline } from './timeline';
import { fmtHm, fmtIso, HOUR_MS, MIN_MS, parseIso } from './time';

/** iOS keeps at most 64 pending local notifications; stay below it. */
export const MAX_NOTIFICATIONS = 60;
export const NOTIFICATION_HORIZON_HOURS = 48;

export type NotificationKind = 'before_off' | 'charge' | 'power_back';

export interface PlannedNotification {
  /** Stable: the same event gets the same id on every rebuild, so the client can cancel and replace it. */
  id: string;
  kind: NotificationKind;
  /** ISO time with the Kyiv offset. */
  at: string;
  titleKey: string;
  bodyKey: string;
  /** An optional second sentence; the client joins it to the body with a space. */
  extraKey?: string;
  params: ReasonParams;
}

export interface NotificationPrefs {
  /** Warn this many minutes before an outage. 0 turns the warning off. */
  leadMinutes: number;
  /** Do not notify between these Kyiv times, "HH:MM". May wrap over midnight. */
  quietHours?: { start: string; end: string };
  /** Remind about charging when the light is due back. Default true. */
  chargeReminders?: boolean;
}

export interface NotificationInput {
  now: string;
  days: ScheduleDay[];
  plan: Plan;
  devices: readonly Device[];
  prefs: NotificationPrefs;
}

function inQuietHours(ms: number, quiet?: { start: string; end: string }): boolean {
  if (!quiet) return false;
  const hm = fmtHm(ms);
  return quiet.start <= quiet.end ? hm >= quiet.start && hm < quiet.end : hm >= quiet.start || hm < quiet.end;
}

/**
 * Local notifications for the next 48 hours, built from the cached schedule and the plan.
 * They are scheduled ahead of time, so they work without a network.
 * Texts are i18n keys with parameters; the planner knows no language.
 */
export function buildNotificationSchedule(input: NotificationInput): PlannedNotification[] {
  const now = parseIso(input.now);
  const horizonEnd = now + NOTIFICATION_HORIZON_HOURS * HOUR_MS;
  const result: PlannedNotification[] = [];
  const lead = Math.max(0, Math.round(input.prefs.leadMinutes));
  const names = new Map(input.devices.map((d) => [d.id, d.name]));

  // In an emergency there is no schedule to warn about: the screen carries the plan.
  if (input.plan.mode === 'emergency') return [];

  // A day of lookahead, so an outage cut by the horizon still says when it ends if the schedule shows it.
  const segments = buildTimeline(input.days, now, horizonEnd, 24 * HOUR_MS);
  const toCheck = input.devices
    .filter((d) => d.capacityWh !== null && d.priority <= 2)
    .map((d) => d.name)
    .sort();

  // Moments (ms) that already have a charge reminder. By full time, not "HH:MM": a charge today at 16:00
  // must not hide "the light is back at 16:00" tomorrow.
  const chargeAt = new Set<number>();
  const byTime = new Map<string, string[]>();
  for (const action of input.plan.actions) {
    if (action.kind !== 'charge') continue;
    const at = parseIso(action.at);
    if (at <= now + 30_000 || at > horizonEnd) continue;
    const list = byTime.get(action.at) ?? [];
    list.push(names.get(action.deviceId) ?? action.deviceId);
    byTime.set(action.at, list);
  }
  if (input.prefs.chargeReminders !== false) {
    for (const [iso, list] of byTime) {
      const at = parseIso(iso);
      if (inQuietHours(at, input.prefs.quietHours)) continue;
      const action = input.plan.actions.find((a) => a.kind === 'charge' && a.at === iso);
      const devices = [...new Set(list)].sort().join(', ');
      chargeAt.add(at);
      result.push({
        id: `charge:${iso}`,
        kind: 'charge',
        at: iso,
        titleKey: 'notify.charge.title',
        bodyKey: 'notify.charge.body',
        params: { devices, count: list.length, ...(action?.targetLevel !== undefined ? { level: Math.round(action.targetLevel * 100) } : {}) },
      });
    }
  }

  for (const seg of segments) {
    if (seg.on) {
      if (seg.start > now + 30_000 && input.prefs.chargeReminders !== false && !chargeAt.has(seg.start)) {
        if (!inQuietHours(seg.start, input.prefs.quietHours)) {
          result.push({
            id: `power_back:${fmtIso(seg.start)}`,
            kind: 'power_back',
            at: fmtIso(seg.start),
            titleKey: 'notify.powerBack.title',
            bodyKey: 'notify.powerBack.body',
            params: { time: fmtHm(seg.start) },
          });
        }
      }
      continue;
    }
    if (lead === 0) continue;
    const at = seg.start - lead * MIN_MS;
    if (at <= now + 30_000 || seg.start >= horizonEnd) continue;
    if (inQuietHours(at, input.prefs.quietHours)) continue;
    const open = seg.openEnd && seg.fullEnd === undefined;
    const base: ReasonParams = { minutes: lead, time: fmtHm(seg.start) };
    if (!open) base.until = fmtHm(seg.fullEnd ?? seg.end);
    let bodyKey = open ? 'notify.beforeOff.bodyOpen' : 'notify.beforeOff.body';
    if (seg.allMaybe) bodyKey = open ? 'notify.beforeOff.bodyMaybeOpen' : 'notify.beforeOff.bodyMaybe';
    if (toCheck.length > 0) base.devices = toCheck.join(', ');
    result.push({
      id: `before_off:${fmtIso(seg.start)}`,
      kind: 'before_off',
      at: fmtIso(at),
      titleKey: seg.allMaybe ? 'notify.beforeOff.titleMaybe' : 'notify.beforeOff.title',
      bodyKey,
      ...(toCheck.length > 0 ? { extraKey: 'notify.beforeOff.check' } : {}),
      params: base,
    });
  }

  result.sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : a.id < b.id ? -1 : 1));
  return result.slice(0, MAX_NOTIFICATIONS);
}

function fingerprint(n: PlannedNotification): string {
  return JSON.stringify([n.at, n.titleKey, n.bodyKey, n.extraKey ?? null, n.params]);
}

/**
 * Compares what is already scheduled with what should be. Cancel the ids that are gone or changed,
 * schedule the new or changed ones. A schedule change therefore replaces only the notifications it touches.
 */
export function reconcileNotifications(
  previous: readonly PlannedNotification[],
  next: readonly PlannedNotification[],
): { cancel: string[]; schedule: PlannedNotification[] } {
  const before = new Map(previous.map((n) => [n.id, fingerprint(n)]));
  const after = new Map(next.map((n) => [n.id, fingerprint(n)]));
  const cancel: string[] = [];
  for (const [id, print] of before) {
    if (after.get(id) !== print) cancel.push(id);
  }
  const schedule = next.filter((n) => before.get(n.id) !== after.get(n.id));
  return { cancel: cancel.sort(), schedule };
}
