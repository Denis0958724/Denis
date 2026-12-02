import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { PlanAction } from '@/domain/types';
import { kv } from '@/storage/kv';

export interface DoneMark {
  /** When the action was due, as shown when the user ticked it. */
  at: number;
  /** When the user ticked it. */
  markedAt: number;
}

export function doneKey(action: Pick<PlanAction, 'kind' | 'deviceId'>): string {
  return `${action.kind}:${action.deviceId}`;
}

const SAME_ACTION_MS = 30 * 60_000;

/**
 * Action ids contain the start time, and for actions due now that start moves with the clock.
 * So a mark matches an action of the same kind and device when the due times are close, or when
 * both were due "now" and the mark is younger than the action's length (at least an hour).
 */
export function isDone(marks: Record<string, DoneMark[]>, action: PlanAction, now: number): boolean {
  const list = marks[doneKey(action)];
  if (!list?.length) return false;
  const at = Date.parse(action.at);
  const validMs = Math.max(60, action.durationMin ?? 0) * 60_000;
  return list.some(
    (m) =>
      Math.abs(at - m.at) <= SAME_ACTION_MS ||
      (at <= now + 60_000 && m.at <= m.markedAt + 60_000 && now - m.markedAt <= validMs),
  );
}

interface DoneState {
  marks: Record<string, DoneMark[]>;
  toggle: (action: PlanAction, now: number) => void;
  prune: (now: number) => void;
}

export const useDoneMarks = create<DoneState>()(
  persist(
    (set) => ({
      marks: {},
      toggle: (action, now) =>
        set((s) => {
          const key = doneKey(action);
          const at = Date.parse(action.at);
          const list = s.marks[key] ?? [];
          const next = isDone(s.marks, action, now)
            ? list.filter((m) => !isDone({ [key]: [m] }, action, now))
            : [...list, { at, markedAt: now }];
          return { marks: { ...s.marks, [key]: next } };
        }),
      prune: (now) =>
        set((s) => ({
          marks: Object.fromEntries(
            Object.entries(s.marks)
              .map(([k, list]) => [k, list.filter((m) => now - m.markedAt < 48 * 3_600_000)] as const)
              .filter(([, list]) => list.length > 0),
          ),
        })),
    }),
    { name: 'plan-done.v2', storage: createJSONStorage(() => kv) },
  ),
);
