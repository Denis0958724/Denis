import { useMemo } from 'react';

import type { Plan, PowerNow, Risk, ScheduleDay } from '@/domain/types';
import { useDevices } from '@/features/devices/store';
import { useSettings } from '@/features/settings/store';
import { buildPlan, fmtIso } from '@/planner';

export interface PlanOptions {
  powerNow?: PowerNow;
  outageConfirmed?: boolean;
  risk?: Risk;
}

/** Plan for the next 24 hours from the cached schedule and the user's devices. Pure and offline. */
export function usePlan(days: ScheduleDay[], now: number, opts: PlanOptions = {}): Plan | null {
  const devices = useDevices((s) => s.devices);
  const leadMinutes = useSettings((s) => s.notifyLeadMinutes);
  const { powerNow = 'unknown', outageConfirmed = false, risk = 'low' } = opts;
  return useMemo(() => {
    if (devices.length === 0) return null;
    try {
      return buildPlan({
        now: fmtIso(now),
        horizonHours: 24,
        days,
        powerNow,
        outageConfirmed,
        risk,
        devices,
        prefs: { leadMinutes },
      });
    } catch {
      return null;
    }
  }, [days, now, devices, leadMinutes, powerNow, outageConfirmed, risk]);
}
