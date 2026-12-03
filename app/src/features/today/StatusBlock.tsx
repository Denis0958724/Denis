import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Card } from '@/components/ui/Card';
import { DayStrip } from '@/components/ui/DayStrip';
import { Text } from '@/components/ui/Text';
import type { ScheduleSlot } from '@/domain/types';
import type { Language } from '@/features/settings/store';
import { formatCountdown, formatDuration } from '@/i18n/format';
import { Icon } from '@/icons/Icon';
import { fmtHm, type PowerStatus } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export interface StatusBlockProps {
  status: PowerStatus;
  now: number;
  nowMinutes: number;
  todaySlots: ScheduleSlot[];
  locationLabel: string | null;
  lang: Language;
  isManual?: boolean;
  onOpenSchedule: () => void;
}

interface Timer {
  labelKey: string;
  at: number;
}

export function pickTimer(status: PowerStatus): Timer | null {
  if (status.state === 'on' && status.nextNotOn) {
    return { labelKey: status.nextNotOn.state === 'off' ? 'today.untilOff' : 'today.untilMaybe', at: status.nextNotOn.at };
  }
  if ((status.state === 'off' || status.state === 'maybe') && status.nextOn) {
    return { labelKey: 'today.untilOn', at: status.nextOn };
  }
  return null;
}

export function StatusBlock({ status, now, nowMinutes, todaySlots, locationLabel, lang, isManual, onOpenSchedule }: StatusBlockProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const timer = pickTimer(status);

  const title =
    status.state === 'on'
      ? t('power.on')
      : status.state === 'off'
        ? t('power.off')
        : status.state === 'maybe'
          ? t('today.statusMaybe')
          : t('today.statusUnknown');
  const tone = status.state === 'on' ? 'powerOnSoft' : status.state === 'unknown' ? 'surface' : 'powerOffSoft';

  const minutesLeft = timer ? Math.max(0, Math.round((timer.at - now) / 60_000)) : 0;
  const timerLabel = timer ? t(timer.labelKey) : '';

  return (
    <Card size="block" tone={tone}>
      <View style={styles.head} role="heading" aria-live="polite">
        <Icon name={status.state === 'on' ? 'power-on' : 'power-off'} size={32} color={colors.text} />
        <View style={styles.headText}>
          <Text variant="h1">{title}</Text>
          {locationLabel ? (
            <Text variant="caption" tone="text2" numberOfLines={1}>
              {locationLabel}
            </Text>
          ) : null}
        </View>
      </View>

      {timer ? (
        <View
          style={styles.timer}
          accessible
          accessibilityLabel={t('today.timerA11y', {
            label: timerLabel,
            duration: formatDuration(minutesLeft, lang),
            time: fmtHm(timer.at),
          })}
        >
          <Text variant="caption" tone="text2">
            {timerLabel}
          </Text>
          <View style={styles.timerRow}>
            <Text variant="display" numberOfLines={1} adjustsFontSizeToFit>
              {formatCountdown(minutesLeft)}
            </Text>
            <Text variant="bodyStrong" tone="text2" tabular>
              {t('today.atTime', { time: fmtHm(timer.at) })}
            </Text>
          </View>
        </View>
      ) : status.state !== 'unknown' ? (
        <Text tone="text2">
          {status.dataEndsAt
            ? t(isManual ? 'today.noChangeManualUntil' : 'today.noChangeUntil', { time: fmtHm(status.dataEndsAt) })
            : t(isManual ? 'today.noChangeManual' : 'today.noChange')}
        </Text>
      ) : null}

      {todaySlots.length > 0 ? (
        <DayStrip
          slots={todaySlots}
          nowMinutes={nowMinutes}
          onPress={onOpenSchedule}
          accessibilityHint={t('dayStrip.openSchedule')}
        />
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  headText: { flex: 1, gap: space.xxs },
  timer: { gap: space.xxs },
  timerRow: { flexDirection: 'row', alignItems: 'baseline', gap: space.sm, flexWrap: 'wrap' },
});
