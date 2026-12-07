import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import type { OutageReportState } from '@/api/types';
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

export interface LocalReportStatus {
  state: OutageReportState;
  at: number;
}

export interface StatusBlockProps {
  status: PowerStatus;
  now: number;
  nowMinutes: number;
  todaySlots: ScheduleSlot[];
  locationLabel: string | null;
  lang: Language;
  isManual?: boolean;
  /** Active user outage report ("Power went out now" / "Power is back"), used when it disagrees with the schedule. */
  localReport?: LocalReportStatus | null;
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

export interface EffectiveDisplayStatus {
  state: PowerStatus['state'];
  timer: Timer | null;
  overriddenByReportAt: number | null;
}

/**
 * Resolves what the main Today status card should show (BUG-024):
 * when the user has an active local report that disagrees with the schedule,
 * reflect the user's reported power state and hide the contradictory schedule countdown.
 */
export function effectiveDisplayStatus(
  status: PowerStatus,
  localReport?: LocalReportStatus | null,
): EffectiveDisplayStatus {
  if (localReport && localReport.state !== status.state) {
    return {
      state: localReport.state,
      timer: null,
      overriddenByReportAt: localReport.at,
    };
  }
  return {
    state: status.state,
    timer: pickTimer(status),
    overriddenByReportAt: null,
  };
}

export function StatusBlock({
  status,
  now,
  nowMinutes,
  todaySlots,
  locationLabel,
  lang,
  isManual,
  localReport,
  onOpenSchedule,
}: StatusBlockProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const display = effectiveDisplayStatus(status, localReport);
  const timer = display.timer;

  const title =
    display.state === 'on'
      ? t('power.on')
      : display.state === 'off'
        ? t('power.off')
        : display.state === 'maybe'
          ? t('today.statusMaybe')
          : t('today.statusUnknown');
  const tone = display.state === 'on' ? 'powerOnSoft' : display.state === 'unknown' ? 'surface' : 'powerOffSoft';
  const frameHighlight = display.state === 'on' ? 'powerOn' : display.state === 'off' ? 'powerOff' : undefined;

  const minutesLeft = timer ? Math.max(0, Math.round((timer.at - now) / 60_000)) : 0;
  const timerLabel = timer ? t(timer.labelKey) : '';

  return (
    <Card size="block" tone={tone} highlight={frameHighlight} emphasized>
      <View style={[styles.head, { borderBottomColor: colors.border }]} role="heading" aria-live="polite">
        <Icon name={display.state === 'on' ? 'power-on' : 'power-off'} size={32} color={colors.text} />
        <View style={styles.headText}>
          <Text variant="h1">{title}</Text>
          {locationLabel ? (
            <Text variant="caption" tone="text2" numberOfLines={1}>
              {locationLabel}
            </Text>
          ) : null}
        </View>
      </View>

      {display.overriddenByReportAt !== null ? (
        <Text tone="text2" tabular>
          {t('today.byYourReportAt', { time: fmtHm(display.overriddenByReportAt) })}
        </Text>
      ) : timer ? (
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
      ) : display.state !== 'unknown' ? (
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
  head: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingBottom: space.sm, borderBottomWidth: 1 },
  headText: { flex: 1, gap: space.xxs },
  timer: { gap: space.xxs, paddingTop: space.xxs },
  timerRow: { flexDirection: 'row', alignItems: 'baseline', gap: space.sm, flexWrap: 'wrap' },
});
