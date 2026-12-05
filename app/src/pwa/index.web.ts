import { useCallback, useEffect, useState } from 'react';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

declare global {
  interface Window {
    __svitloInstallPrompt?: BeforeInstallPromptEvent | null;
  }
}

export interface InstallPromptHook {
  canInstall: boolean;
  isStandalone: boolean;
  /** iPhone/iPad Safari, not installed yet: iOS has no install prompt, the user adds it by hand (T-125). */
  iosInstallHint: boolean;
  promptInstall: () => Promise<'accepted' | 'dismissed' | 'unavailable'>;
}

/**
 * iPhone, iPod or iPad (iPadOS reports itself as a Mac with touch). On iOS installing is done by hand
 * through Share -> Add to Home Screen, and web push works only in the installed app (iOS 16.4+).
 */
export function isIosDevice(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  const iPadOs = navigator.platform === 'MacIntel' && (navigator.maxTouchPoints ?? 0) > 1;
  return /iPad|iPhone|iPod/.test(ua) || iPadOs;
}

export function isStandalonePwa(): boolean {
  if (typeof window === 'undefined') return false;
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return (
    window.matchMedia?.('(display-mode: standalone)').matches === true ||
    nav.standalone === true
  );
}

export async function clearPwaDataCache(): Promise<void> {
  if (typeof window === 'undefined') return;
  if ('serviceWorker' in navigator && navigator.serviceWorker.controller) {
    navigator.serviceWorker.controller.postMessage({ type: 'CLEAR_DATA_CACHE' });
  }
  if ('caches' in window) {
    await window.caches.delete('svitlo-data-v1').catch(() => undefined);
  }
}

export function useInstallPrompt(): InstallPromptHook {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(() =>
    typeof window !== 'undefined' ? window.__svitloInstallPrompt ?? null : null,
  );
  const [standalone, setStandalone] = useState<boolean>(() => isStandalonePwa());

  useEffect(() => {
    if (typeof window === 'undefined') return;

    const onBeforeInstall = (event: Event) => {
      event.preventDefault();
      const promptEvent = event as BeforeInstallPromptEvent;
      window.__svitloInstallPrompt = promptEvent;
      setDeferred(promptEvent);
    };

    const onInstalled = () => {
      window.__svitloInstallPrompt = null;
      setDeferred(null);
      setStandalone(true);
    };

    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onInstalled);
    };
  }, []);

  const promptInstall = useCallback(async () => {
    const target = deferred ?? (typeof window !== 'undefined' ? window.__svitloInstallPrompt : null);
    if (!target) return 'unavailable';
    await target.prompt();
    const { outcome } = await target.userChoice;
    if (typeof window !== 'undefined') {
      window.__svitloInstallPrompt = null;
    }
    setDeferred(null);
    return outcome;
  }, [deferred]);

  return {
    canInstall: deferred !== null && !standalone,
    isStandalone: standalone,
    iosInstallHint: !standalone && isIosDevice(),
    promptInstall,
  };
}
