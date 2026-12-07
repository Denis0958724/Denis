import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { DayStrip } from '@/components/ui/DayStrip';
import { toSpans, type Span } from '@/components/ui/slots';
import { Text } from '@/components/ui/Text';
import type { ScheduleDay } from '@/domain/types';
import { isLocalDay } from '@/features/schedule/manual/manualSchedule';
import type { Language } from '@/features/settings/store';
import { formatDuration } from '@/i18n/format';
import { fmtHm } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import {
  diffChangedOutageSpans,
  formatShortDate,
  formatSpanRange,
  pickPreviousSlotsFromHistory,
  summarizeSpans,
  type HistoryVersion,
  waitingTitle,
} from './helpers';
import { useMinuteNow } from '@/features/today/useNow';

import { changedLabel } from './changedLabel';

export interface DayScheduleViewProps {
  day: ScheduleDay | null;
  targetDate: string;
  dayTitle: string;
  lang: Language;
  nowMinutes?: number | null;
  versions?: HistoryVersion[];
  onRefresh: () => void;
  refreshing?: boolean;
}

function stateColor(state: Span['state'], colors: ReturnType<typeof useTheme>['colors']): string {
  if (state === 'on') return colors.powerOn;
  if (state === 'off') return colors.powerOff;
  return colors.maybe;
}

export function DayScheduleView({
  day,
  targetDate,
  dayTitle,
  lang,
  nowMinutes,
  versions,
  onRefresh,
  refreshing,
}: DayScheduleViewProps) {
  const { t } = useTranslation();
  const now = useMinuteNow();
  const { colors } = useTheme();
  const [showAllVersions, setShowAllVersions] = useState(false);

  const spans = useMemo(() => (day?.status === 'schedule' ? toSpans(day.slots) : []), [day]);
  const summary = useMemo(() => summarizeSpans(spans), [spans]);
  const previousSlots = useMemo(
    () => (day ? pickPreviousSlotsFromHistory(day, versions) : null),
    [day, versions],
  );
  const removedSpans = useMemo(
    () => (day?.status === 'schedule' ? diffChangedOutageSpans(day.slots, previousSlots) : []),
    [day, previousSlots],
  );

  const manual = isLocalDay(day);
  const photo = day?.kind === 'photo';
  const changedTime = !manual && day?.changed_at ? fmtHm(Date.parse(day.changed_at)) : null;
  const changed = !manual && day?.changed_at ? changedLabel(day.changed_at, now, lang) : null;
  const hasChange = !manual && Boolean(changedTime || removedSpans.length > 0 || (versions && versions.length > 1));

  if (!day) {
    return (
      <Card>
        <Text variant="h3">{`${dayTitle} · ${formatShortDate(targetDate, lang)}`}</Text>
        <Text tone="text2">{t('schedule.emptyDay')}</Text>
        <Button label={t('common.refresh')} variant="secondary" onPress={onRefresh} busy={refreshing} style={styles.cta} />
      </Card>
    );
  }

  if (day.status === 'emergency') {
    return (
      <View style={styles.stack}>
        <Banner
          tone="danger"
          title={t('today.emergencyTitle')}
          body={t('today.emergencyBody')}
          actionLabel={t('common.refresh')}
          onAction={onRefresh}
        />
      </View>
    );
  }

  if (day.status === 'waiting') {
    const title = waitingTitle(targetDate, now, lang);
    return (
      <Banner
        tone="neutral"
        title={t(title.key, title.params ?? {})}
        body={t('today.waitingBody')}
        actionLabel={t('common.refresh')}
        onAction={onRefresh}
      />
    );
  }

  return (
    <View style={styles.stack}>
      <Card highlight={hasChange ? 'warning' : undefined}>
        <View style={styles.headerRow}>
          <Text variant="h3">{`${dayTitle} · ${formatShortDate(day.date, lang)}`}</Text>
          {changedTime ? (
            <Text variant="caption" tone="warning" tabular>
              {changed ? t(changed.key, changed.params) : null}
            </Text>
          ) : null}
        </View>

        <DayStrip slots={day.slots} nowMinutes={nowMinutes} />

        <View style={styles.summaryRow}>
          <Text variant="caption" tone="text2" tabular>
            {t('schedule.summaryOff', { duration: formatDuration(summary.offMin, lang) })}
          </Text>
          {summary.maybeMin > 0 ? (
            <Text variant="caption" tone="text2" tabular>
              {t('schedule.summaryMaybe', { duration: formatDuration(summary.maybeMin, lang) })}
            </Text>
          ) : null}
          {manual ? (
            <Text variant="caption" tone="text2">
              {t(photo ? 'schedule.kindPhoto' : 'schedule.kindManual')}
            </Text>
          ) : day.kind === 'forecast' ? (
            <Text variant="caption" tone="text2">
              {t('schedule.kindForecast')}
            </Text>
          ) : null}
        </View>

        {removedSpans.length > 0 ? (
          <View style={[styles.oldBox, { backgroundColor: colors.warningSoft }]}>
            <Text variant="caption" tone="text2">
              {t('schedule.previousOutages')}
            </Text>
            <View style={styles.oldList}>
              {removedSpans.map((span) => (
                <Text
                  key={`${span.start}-${span.end}-${span.state}`}
                  variant="body"
                  tone="text2"
                  tabular
                  style={styles.struck}
                >
                  {formatSpanRange(span)}
                </Text>
              ))}
            </View>
          </View>
        ) : null}
      </Card>

      <Card>
        <Text variant="h3">{t('schedule.windowsTitle')}</Text>
        <View style={styles.windows}>
          {spans.map((span, idx) => {
            const dur = formatDuration(span.end - span.start, lang);
            const stateText =
              span.state === 'on'
                ? t('power.on')
                : span.state === 'off'
                  ? t('power.off')
                  : t('power.maybe');
            const isLast = idx === spans.length - 1;
            return (
              <View
                key={`${span.start}-${span.end}-${span.state}`}
                style={[
                  styles.windowRow,
                  !isLast ? { borderBottomWidth: 1, borderBottomColor: colors.border } : null,
                ]}
              >
                <View style={[styles.swatch, { backgroundColor: stateColor(span.state, colors) }]} />
                <View style={styles.windowMain}>
                  <Text variant="bodyStrong" tabular>
                    {formatSpanRange(span)}
                  </Text>
                  <Text variant="caption" tone="text2">
                    {stateText}
                  </Text>
                </View>
                <Text variant="body" tone="text2" tabular>
                  {dur}
                </Text>
              </View>
            );
          })}
        </View>
      </Card>

      {!manual && versions && versions.length > 1 ? (
        <Card tone="surface2">
          <View style={styles.headerRow}>
            <Text variant="caption" tone="text2" tabular>
              {t('schedule.versionsCount', { count: versions.length })}
            </Text>
            <Button
              variant="text"
              label={showAllVersions ? t('common.close') : t('schedule.showHistory')}
              onPress={() => setShowAllVersions((prev) => !prev)}
            />
          </View>
          {showAllVersions ? (
            <View style={styles.historyList}>
              {[...versions].reverse().map((ver) => {
                const verSummary = summarizeSpans(toSpans(ver.slots));
                const fetched = fmtHm(Date.parse(ver.fetched_at));
                return (
                  <View key={ver.version_hash} style={[styles.historyRow, { borderTopColor: colors.border }]}>
                    <Text variant="caption" tone={ver.is_current ? 'text' : 'text2'} tabular>
                      {ver.is_current
                        ? t('schedule.versionCurrent', { time: fetched })
                        : t('schedule.versionOld', { time: fetched })}
                    </Text>
                    <Text variant="caption" tone="text2" tabular>
                      {ver.status === 'schedule'
                        ? t('schedule.summaryOff', { duration: formatDuration(verSummary.offMin, lang) })
                        : t(`schedule.status_${ver.status}`)}
                    </Text>
                  </View>
                );
              })}
            </View>
          ) : null}
        </Card>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: { gap: space.md },
  cta: { alignSelf: 'flex-start' },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: space.xs },
  summaryRow: { flexDirection: 'row', flexWrap: 'wrap', gap: space.md },
  oldBox: { borderRadius: radius.sm, padding: space.sm, gap: space.xxs },
  oldList: { flexDirection: 'row', flexWrap: 'wrap', gap: space.md },
  struck: { textDecorationLine: 'line-through' },
  windows: { gap: 0 },
  windowRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingVertical: space.sm,
    minHeight: 48,
  },
  swatch: { width: 12, height: 12, borderRadius: radius.sm },
  windowMain: { flex: 1, gap: space.xxs },
  historyList: { gap: space.xs },
  historyRow: {
    borderTopWidth: 1,
    paddingTop: space.xs,
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: space.sm,
  },
});
