import { useCallback } from 'react';

export interface InstallPromptHook {
  canInstall: boolean;
  isStandalone: boolean;
  iosInstallHint: boolean;
  promptInstall: () => Promise<'accepted' | 'dismissed' | 'unavailable'>;
}

export function isStandalonePwa(): boolean {
  return false;
}

/** The native app is already installed; the iPhone install hint is a web-only thing. */
export function isIosDevice(): boolean {
  return false;
}

export async function clearPwaDataCache(): Promise<void> {
  // No-op on native platforms.
}

export function useInstallPrompt(): InstallPromptHook {
  const promptInstall = useCallback(async () => 'unavailable' as const, []);
  return {
    canInstall: false,
    isStandalone: false,
    iosInstallHint: false,
    promptInstall,
  };
}
