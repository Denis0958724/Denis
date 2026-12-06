import { Animated, Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { deviceDisplayName } from '@/features/devices/displayName';

import { ChargeBar } from '@/components/ui/ChargeBar';
import { Text } from '@/components/ui/Text';
import { usePressFeedback } from '@/components/ui/usePressFeedback';
import type { Device, PlanForecast } from '@/domain/types';
import type { Language } from '@/features/settings/store';
import { formatDuration, formatPercent } from '@/i18n/format';
import { deviceIcon, Icon } from '@/icons/Icon';
import { fmtHm, forecastSpreadHours } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

export interface DeviceCardProps {
  device: Device;
  source: Device | null;
  forecast: PlanForecast | null;
  lang: Language;
  onPress: () => void;
}

export function forecastText(
  t: (k: string, p?: Record<string, string | number>) => string,
  device: Device,
  source: Device | null,
  forecast: PlanForecast | null,
  lang: Language,
): string | null {
  const hasBattery = (device.capacityWh ?? 0) > 0;
  if (!hasBattery && !source) return t('device.noBackup');
  if (!forecast || forecast.idle) return hasBattery ? null : t('device.poweredBy', { device: source ? deviceDisplayName(source, t) : '' });
  if (forecast.runsUntil) return t('device.lastsUntil', { time: fmtHm(Date.parse(forecast.runsUntil)) });
  if (forecast.autonomyH !== null && forecast.autonomyH !== undefined) {
    return forecast.autonomyH >= 72
      ? t('device.lastsLong')
      : t('device.lastsFor', { duration: formatDuration(forecast.autonomyH * 60, lang) });
  }
  return t('device.lastsHorizon');
}

/**
 * "Forecast refined from your data", with the accuracy when the card shows how long the device lasts
 * (section 5.5 of the main brief). Only for devices that have personal estimates from real readings.
 */
export function personalText(
  t: (k: string, p?: Record<string, string | number>) => string,
  device: Device,
  forecast: PlanForecast | null,
  lang: Language,
): string | null {
  const personal = device.personal;
  if (!personal || personal.n === 0 || !((device.capacityWh ?? 0) > 0)) return null;
  const hours = forecast?.autonomyH;
  if (hours !== null && hours !== undefined && hours > 0 && hours < 72 && !forecast?.runsUntil) {
    const spreadMin = Math.max(5, Math.round(forecastSpreadHours(hours, personal) * 60));
    return t('device.personalRefinedSpread', { spread: formatDuration(spreadMin, lang) });
  }
  return t('device.personalRefined');
}

export function DeviceCard({ device, source, forecast, lang, onPress }: DeviceCardProps) {
  const { t } = useTranslation();
  const { colors, scheme } = useTheme();
  const feedback = usePressFeedback();
  const hasBattery = (device.capacityWh ?? 0) > 0;
  const percent = formatPercent(device.level, lang);
  const line = forecastText((k, p) => t(k, p ?? {}), device, source, forecast, lang);
  const refined = personalText((k, p) => t(k, p ?? {}), device, forecast, lang);
  const estimate = device.levelSource === 'estimate';

  return (
    <Pressable
      onPress={onPress}
      onPressIn={feedback.onPressIn}
      onPressOut={feedback.onPressOut}
      onFocus={feedback.onFocus}
      onBlur={feedback.onBlur}
      role="button"
      accessibilityLabel={[deviceDisplayName(device, t), hasBattery ? percent : null, line, refined].filter(Boolean).join(', ')}
      accessibilityHint={t('device.editHint')}
    >
      <Animated.View
        style={[
          styles.card,
          {
            backgroundColor: colors.surface,
            borderColor: feedback.focused ? colors.text : scheme === 'dark' ? colors.border : 'transparent',
            transform: [{ scale: feedback.scale }],
          },
          scheme === 'light' ? [styles.elevated, { shadowColor: colors.text }] : null,
        ]}
      >
        <View style={styles.head}>
          <Icon name={deviceIcon[device.kind]} size={24} color={colors.text2} />
          <Text variant="bodyStrong" numberOfLines={1} style={styles.name}>
            {deviceDisplayName(device, t)}
          </Text>
          {hasBattery ? (
            <Text variant="bodyStrong" tabular>
              {percent}
            </Text>
          ) : null}
        </View>
        {hasBattery ? <ChargeBar level={device.level} accessibilityLabel={percent} /> : null}
        {line || estimate ? (
          <Text variant="caption" tone="text2" tabular>
            {[line, estimate ? t('device.estimated') : null].filter(Boolean).join(' · ')}
          </Text>
        ) : null}
        {refined ? (
          <Text variant="caption" tone="text2" tabular>
            {refined}
          </Text>
        ) : null}
      </Animated.View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: radius.card, borderWidth: 1, padding: space.md, gap: space.sm, minHeight: 48 },
  elevated: { elevation: 1, shadowOpacity: 0.06, shadowRadius: 2, shadowOffset: { width: 0, height: 1 } },
  head: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  name: { flex: 1 },
});
