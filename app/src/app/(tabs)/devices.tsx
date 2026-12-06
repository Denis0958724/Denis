import { router } from 'expo-router';
import { useMemo } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { staggerDelay } from '@/components/ui/fadeInPlan';
import { Screen } from '@/components/ui/Screen';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { DeviceCard } from '@/features/devices/DeviceCard';
import { usePersonalDevices } from '@/features/devices/readings';
import { useDevices } from '@/features/devices/store';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import { useMinuteNow } from '@/features/today/useNow';
import { usePlan } from '@/features/today/usePlan';
import { Icon } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export default function DevicesScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const lang = useSettings((s) => s.language);
  const stored = useDevices((s) => s.devices);
  const hydrated = useDevices((s) => s.hydrated);
  const now = useMinuteNow();
  // Cards say "forecast refined from your data" for devices with readings of their own (T-019).
  const devices = usePersonalDevices(stored, now);
  const { days } = useSchedule();
  const plan = usePlan(days, now);

  const forecasts = useMemo(() => new Map((plan?.forecasts ?? []).map((f) => [f.deviceId, f])), [plan]);
  const byId = useMemo(() => new Map(devices.map((d) => [d.id, d])), [devices]);
  const sorted = useMemo(
    () => [...devices].sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name)),
    [devices],
  );

  const addPhoto = () => router.push('/device/photo');
  const addManual = () => router.push('/device/edit');

  return (
    <Screen>
      <Text variant="h1" role="heading">
        {t('tabs.devices')}
      </Text>
      <View style={styles.actions}>
        <Button
          label={t('device.add')}
          onPress={addPhoto}
          icon={<Icon name="camera" size={20} color={colors.onPrimary} />}
          style={styles.grow}
        />
        <Button label={t('device.addManual')} variant="secondary" onPress={addManual} style={styles.grow} />
      </View>
      {!hydrated ? (
        <View style={styles.list} aria-busy>
          <Skeleton height={96} rounded="card" />
          <Skeleton height={96} rounded="card" />
        </View>
      ) : sorted.length === 0 ? (
        <FadeIn>
          <Card>
            <Text variant="h3">{t('device.emptyTitle')}</Text>
            <Text tone="text2">{t('device.emptyBody')}</Text>
          </Card>
        </FadeIn>
      ) : (
        <View style={styles.list}>
          {sorted.map((d, idx) => (
            <FadeIn key={d.id} delay={staggerDelay(idx)}>
              <DeviceCard
                device={d}
                source={d.poweredBy ? (byId.get(d.poweredBy) ?? null) : null}
                forecast={forecasts.get(d.id) ?? null}
                lang={lang}
                onPress={() => router.push({ pathname: '/device/edit', params: { id: d.id } })}
              />
            </FadeIn>
          ))}
          {plan && plan.forecasts.some((f) => !f.idle) ? (
            <Text variant="caption" tone="text2">
              {t('device.forecastNote')}
            </Text>
          ) : null}
        </View>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  grow: { flexGrow: 1 },
  list: { gap: space.sm },
});
