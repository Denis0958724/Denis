import { focusManager, onlineManager, QueryClient } from '@tanstack/react-query';
import * as Network from 'expo-network';
import { AppState, Platform, type AppStateStatus } from 'react-native';

import { NetworkError } from './client';

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Keep showing cached data while offline; refetch on reconnect and when the app comes back.
        networkMode: 'offlineFirst',
        refetchOnReconnect: true,
        refetchOnWindowFocus: true,
        refetchInterval: false,
        retry: (count, error) => error instanceof NetworkError && count < 2,
        gcTime: 24 * 60 * 60_000,
      },
    },
  });
}

let wired = false;

/** Connects TanStack Query to the app lifecycle and network state on native platforms. */
export function wireQueryManagers(): void {
  if (wired || Platform.OS === 'web') return;
  wired = true;
  focusManager.setEventListener((handleFocus) => {
    const sub = AppState.addEventListener('change', (state: AppStateStatus) => handleFocus(state === 'active'));
    return () => sub.remove();
  });
  onlineManager.setEventListener((setOnline) => {
    const sub = Network.addNetworkStateListener((s) => setOnline(s.isConnected !== false));
    return () => sub.remove();
  });
}
