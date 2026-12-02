import { useNetworkState } from 'expo-network';

/** True when the device reports no connection. Unknown counts as online, so we never block on it. */
export function useIsOffline(): boolean {
  const state = useNetworkState();
  return state.isConnected === false || state.isInternetReachable === false;
}
