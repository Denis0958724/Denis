import { QueryClientProvider } from '@tanstack/react-query';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router/stack';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect, useState } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { createQueryClient, wireQueryManagers } from '@/api/queryClient';
import { ensureDemoFromUrl } from '@/demo/store';
import { useSettings } from '@/features/settings/store';
import i18n from '@/i18n';
import { ThemeProvider, useTheme } from '@/theme/ThemeProvider';
import { fonts } from '@/theme/tokens';

SplashScreen.preventAutoHideAsync().catch(() => undefined);

function ThemedStack() {
  const { colors, scheme } = useTheme();

  useEffect(() => {
    SystemUI.setBackgroundColorAsync(colors.bg).catch(() => undefined);
  }, [colors.bg]);

  return (
    <>
      <StatusBar style={scheme === 'dark' ? 'light' : 'dark'} />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.bg },
          animation: 'fade',
          animationDuration: 200,
        }}
      />
    </>
  );
}

export default function RootLayout() {
  const [queryClient] = useState(createQueryClient);
  useEffect(wireQueryManagers, []);
  const [fontsLoaded, fontError] = useFonts({
    [fonts.regular]: require('../../assets/fonts/Onest_400Regular.ttf'),
    [fonts.medium]: require('../../assets/fonts/Onest_500Medium.ttf'),
    [fonts.semibold]: require('../../assets/fonts/Onest_600SemiBold.ttf'),
    [fonts.bold]: require('../../assets/fonts/Onest_700Bold.ttf'),
  });
  const hydrated = useSettings((s) => s.hydrated);
  const language = useSettings((s) => s.language);

  useEffect(() => {
    if (i18n.language !== language) i18n.changeLanguage(language).catch(() => undefined);
  }, [language]);

  const ready = (fontsLoaded || fontError !== null) && hydrated;

  useEffect(() => {
    if (hydrated) ensureDemoFromUrl();
  }, [hydrated]);

  useEffect(() => {
    if (ready) SplashScreen.hide();
  }, [ready]);

  if (!ready) return null;

  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <ThemedStack />
        </ThemeProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
