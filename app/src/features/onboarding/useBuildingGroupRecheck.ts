import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { useSettings } from '@/features/settings/store';

import { recheckBuildingGroup } from './buildingRecheck';

/**
 * Periodically re-verifies queue assignment for address-based locations (once per 24 hours).
 */
export function useBuildingGroupRecheck(): void {
  const queryClient = useQueryClient();
  const region = useSettings((s) => s.region);
  const provider = useSettings((s) => s.provider);
  const queue = useSettings((s) => s.queue);
  const address = useSettings((s) => s.address);
  const buildingId = useSettings((s) => s.buildingId);
  const setLocation = useSettings((s) => s.setLocation);

  useEffect(() => {
    if (!region || !queue || !buildingId) return;
    let alive = true;
    recheckBuildingGroup({ region, provider, queue, buildingId, address })
      .then((res) => {
        if (!alive || !res.changed || !res.nextQueue) return;
        setLocation({
          region,
          queue: res.nextQueue,
          provider: res.nextProvider ?? provider,
          address,
          buildingId,
        });
        queryClient.invalidateQueries({ queryKey: ['schedule'] }).catch(() => undefined);
      })
      .catch(() => undefined);

    return () => {
      alive = false;
    };
  }, [region, provider, queue, address, buildingId, setLocation, queryClient]);
}
