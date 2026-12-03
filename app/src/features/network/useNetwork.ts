import { useNetworkState } from 'expo-network';

import { useDemoStore } from '@/demo/store';

/** True when the device reports no connection. Unknown counts as online, so we never block on it. */
export function useIsOffline(): boolean {
  const demoActive = useDemoStore((s) => s.active);
  const demoStep = useDemoStore((s) => s.step);
  const state = useNetworkState();
  if (demoActive) return demoStep === 'offline';
  return state.isConnected === false || state.isInternetReachable === false;
}
