import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { Card } from '@/components/ui/Card';
import { DayStrip } from '@/components/ui/DayStrip';
import { toSpans } from '@/components/ui/slots';
import { Text } from '@/components/ui/Text';
import type { ScheduleDay } from '@/domain/types';
import { isLocalDay } from '@/features/schedule/manual/manualSchedule';
import type { Language } from '@/features/settings/store';
import { formatDuration } from '@/i18n/format';
import { fmtHm } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { formatShortDate, summarizeSpans } from './helpers';
import { useMinuteNow } from '@/features/today/useNow';

import { changedLabel } from './changedLabel';

export interface WeekScheduleViewProps {
  days: ScheduleDay[];
  todayIso: string;
  tomorrowIso: string;
  lang: Language;
  nowMinutes: number;
  onSelectDate: (date: string) => void;
}

export function WeekScheduleView({
  days,
  todayIso,
  tomorrowIso,
  lang,
  nowMinutes,
  onSelectDate,
}: WeekScheduleViewProps) {
  const { t } = useTranslation();
  const now = useMinuteNow();
  const { colors } = useTheme();

  if (days.length === 0) {
    return (
      <Card>
        <Text tone="text2">{t('schedule.emptyWeek')}</Text>
      </Card>
    );
  }

  return (
    <View style={styles.list}>
      {days.map((day) => {
        const spans = day.status === 'schedule' ? toSpans(day.slots) : [];
        const summary = summarizeSpans(spans);
        const manual = isLocalDay(day);
        const photo = day.kind === 'photo';
        const changedTime = !manual && day.changed_at ? fmtHm(Date.parse(day.changed_at)) : null;
        const changed = !manual && day.changed_at ? changedLabel(day.changed_at, now, lang) : null;
        const prefix =
          day.date === todayIso
            ? t('schedule.segmentToday')
            : day.date === tomorrowIso
              ? t('schedule.segmentTomorrow')
              : null;
        const heading = prefix ? `${prefix} · ${formatShortDate(day.date, lang)}` : formatShortDate(day.date, lang);

        return (
          <Pressable
            key={day.date}
            role="button"
            accessibilityLabel={heading}
            onPress={() => onSelectDate(day.date)}
            style={({ focused }: { pressed: boolean; focused?: boolean }) => [
              styles.pressWrap,
              focused ? { borderColor: colors.text } : null,
            ]}
          >
            <Card accentLeft={changedTime ? 'warning' : undefined}>
              <View style={styles.row}>
                <Text variant="bodyStrong">{heading}</Text>
                {manual ? (
                  <Text variant="caption" tone="text2" tabular>
                    {`${t(photo ? 'schedule.kindPhoto' : 'schedule.kindManual')} · ${t('schedule.summaryOff', { duration: formatDuration(summary.offMin, lang) })}`}
                  </Text>
                ) : changedTime ? (
                  <Text variant="caption" tone="warning" tabular>
                    {changed ? t(changed.key, changed.params) : null}
                  </Text>
                ) : (
                  <Text variant="caption" tone="text2" tabular>
                    {day.status === 'schedule'
                      ? t('schedule.summaryOff', { duration: formatDuration(summary.offMin, lang) })
                      : t(`schedule.status_${day.status}`)}
                  </Text>
                )}
              </View>
              {day.status === 'schedule' ? (
                <DayStrip
                  slots={day.slots}
                  nowMinutes={day.date === todayIso ? nowMinutes : undefined}
                  height={24}
                  showLabels={day.date === todayIso}
                />
              ) : null}
            </Card>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  list: { gap: space.sm },
  pressWrap: { borderRadius: radius.card, borderWidth: 1, borderColor: 'transparent' },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: space.xs },
});
