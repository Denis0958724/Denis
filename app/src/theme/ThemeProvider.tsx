import { createContext, useContext, useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { useColorScheme } from 'react-native';

import { useSettings } from '@/features/settings/store';

import { resolveScheme, type Scheme } from './scheme';
import { darkColors, lightColors, type ColorTokens } from './tokens';

export interface Theme {
  scheme: Scheme;
  colors: ColorTokens;
}

const ThemeContext = createContext<Theme>({ scheme: 'light', colors: lightColors });

function useHourTick(enabled: boolean): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    if (!enabled) return;
    const msToNextHour = 3_600_000 - (Date.now() % 3_600_000) + 1_000;
    let interval: ReturnType<typeof setInterval> | undefined;
    const timeout = setTimeout(() => {
      setNow(new Date());
      interval = setInterval(() => setNow(new Date()), 3_600_000);
    }, msToNextHour);
    return () => {
      clearTimeout(timeout);
      if (interval) clearInterval(interval);
    };
  }, [enabled]);
  return now;
}

export function ThemeProvider({ children }: PropsWithChildren) {
  const mode = useSettings((s) => s.themeMode);
  const system = useColorScheme();
  const now = useHourTick(mode === 'auto');
  const scheme = resolveScheme(mode, system === 'dark' || system === 'light' ? system : null, now);
  const value = useMemo<Theme>(
    () => ({ scheme, colors: scheme === 'dark' ? darkColors : lightColors }),
    [scheme],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): Theme {
  return useContext(ThemeContext);
}
