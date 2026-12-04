import { router } from 'expo-router';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import { DEMO_STEPS, type DemoStep } from './fixtures';
import { useDemoStore } from './store';

/** How long the schedule-change notice stays on screen (6-8 s by the guide). */
const TOAST_MS = 7000;

const STEP_LABEL_KEY: Record<DemoStep, string> = {
  normal: 'demo.stepNormal',
  changed: 'demo.stepChanged',
  emergency: 'demo.stepEmergency',
  offline: 'demo.stepOffline',
};

/**
 * Compact top bar shown ONLY when ?demo=1 activated demo mode.
 * Sits in normal layout flow above the tab navigator so it never overlaps screen content on 360 px.
 * Shift+D on web toggles the scenario panel cleanly while recording.
 */
export function DemoControls() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();

  const active = useDemoStore((s) => s.active);
  const step = useDemoStore((s) => s.step);
  const panelOpen = useDemoStore((s) => s.panelOpen);
  const pushVisible = useDemoStore((s) => s.pushVisible);
  const setStep = useDemoStore((s) => s.setStep);
  const dismissPush = useDemoStore((s) => s.dismissPush);
  const togglePanel = useDemoStore((s) => s.togglePanel);
  const reset = useDemoStore((s) => s.reset);
  const exit = useDemoStore((s) => s.exit);

  useEffect(() => {
    if (!active || Platform.OS !== 'web' || typeof window === 'undefined') return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.shiftKey && (e.key === 'D' || e.key === 'd')) {
        togglePanel();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [active, togglePanel]);

  // 02_ДИЗАЙН.md 6.4а: the notice disappears by itself after 6-8 seconds or by the cross.
  useEffect(() => {
    if (!pushVisible) return;
    const timer = setTimeout(dismissPush, TOAST_MS);
    return () => clearTimeout(timer);
  }, [pushVisible, dismissPush]);

  if (!active) return null;

  const handleExit = () => {
    exit();
    if (Platform.OS === 'web' && typeof window !== 'undefined' && window.history) {
      const url = new URL(window.location.href);
      url.searchParams.delete('demo');
      window.history.replaceState({}, '', url.pathname + url.search);
    }
    router.replace('/');
  };

  return (
    <View
      style={[
        styles.barWrap,
        {
          paddingTop: insets.top + space.xs,
          backgroundColor: colors.surface,
          borderBottomColor: colors.border,
        },
      ]}
    >
      <View style={styles.barInner}>
        <Text variant="caption" tone="text2" numberOfLines={1} style={styles.stepLabel}>
          {`${t('demo.pill')} · ${t(STEP_LABEL_KEY[step])}`}
        </Text>
        <Pressable
          role="button"
          accessibilityLabel={t('demo.toggleHint')}
          onPress={togglePanel}
          style={({ focused }: { pressed: boolean; focused?: boolean }) => [
            styles.pill,
            {
              backgroundColor: colors.surface2,
              borderColor: focused ? colors.text : colors.border,
            },
          ]}
        >
          <Text variant="caption" tone="text" tabular>
            {t('demo.pill')}
          </Text>
        </Pressable>
      </View>

      {pushVisible ? (
        <View style={styles.toastWrap}>
          <Banner
            tone="warning"
            title={t('demo.pushTitle')}
            body={t('demo.pushBody')}
            onDismiss={dismissPush}
          />
        </View>
      ) : null}

      {panelOpen ? (
        <Card tone="surface2" style={styles.panel}>
          <Text variant="bodyStrong">{t('demo.title')}</Text>
          <View style={styles.stepGrid}>
            {DEMO_STEPS.map((s) => (
              <Button
                key={s}
                variant={step === s ? 'primary' : 'secondary'}
                label={t(STEP_LABEL_KEY[s])}
                onPress={() => setStep(s)}
                style={styles.stepBtn}
              />
            ))}
          </View>
          <View style={styles.footerRow}>
            <Button variant="text" label={t('demo.reset')} onPress={reset} />
            <Button variant="text" label={t('demo.exit')} onPress={handleExit} />
          </View>
        </Card>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  barWrap: {
    zIndex: 50,
    borderBottomWidth: 1,
    paddingHorizontal: space.md,
    paddingBottom: space.xs,
    gap: space.xs,
  },
  barInner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.sm,
    maxWidth: layout.maxWideContentWidth,
    width: '100%',
    alignSelf: 'center',
  },
  stepLabel: {
    flex: 1,
  },
  toastWrap: {
    width: '100%',
    maxWidth: layout.maxWideContentWidth,
    alignSelf: 'center',
  },
  pill: {
    minHeight: layout.minTouchTarget,
    paddingHorizontal: space.md,
    borderRadius: radius.card,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  panel: {
    width: '100%',
    maxWidth: 420,
    alignSelf: 'flex-end',
  },
  stepGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.xs,
  },
  stepBtn: {
    minWidth: 140,
    flexGrow: 1,
  },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: space.sm,
  },
});
