import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Banner, OfflineBanner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { Screen } from '@/components/ui/Screen';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { useDemoStore } from '@/demo/store';
import { useIsOffline } from '@/features/network/useNetwork';
import { hasOfficialScheduleConflict, isLocalDay, isManualDay } from '@/features/schedule/manual/manualSchedule';
import { manualLocationKey, useManualSchedules } from '@/features/schedule/manual/store';
import { DayScheduleView } from '@/features/schedule/screen/DayScheduleView';
import { formatShortDate, pickDayForSegment, type ScheduleSegment } from '@/features/schedule/screen/helpers';
import { useScheduleHistory } from '@/features/schedule/screen/historyApi';
import { ManualScheduleCard } from '@/features/schedule/screen/ManualScheduleCard';
import { PhotoScheduleCard } from '@/features/schedule/screen/PhotoScheduleCard';
import { WeekScheduleView } from '@/features/schedule/screen/WeekScheduleView';
import { findProvider, regionName, sourceLabel, useRegions } from '@/features/schedule/sync/useRegions';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import { kyivMinutes, kyivToday, kyivTomorrow } from '@/features/today/time';
import { useMinuteNow } from '@/features/today/useNow';
import { fmtHm } from '@/planner';
import { space } from '@/theme/tokens';

export default function ScheduleScreen() {
  const { t } = useTranslation();
  const lang = useSettings((s) => s.language);
  const demoActive = useDemoStore((s) => s.active);
  const now = useMinuteNow();
  const offline = useIsOffline();
  const schedule = useSchedule();
  const { regions } = useRegions();
  const saveManualDay = useManualSchedules((s) => s.saveDay);
  const removeManualDay = useManualSchedules((s) => s.removeDay);
  const manualByDate = useManualSchedules((s) =>
    schedule.location ? s.byLocation[manualLocationKey(schedule.location)] : undefined,
  );

  const [segment, setSegment] = useState<ScheduleSegment>('today');
  const [pickedWeekDate, setPickedWeekDate] = useState<string | null>(null);

  const { days, location } = schedule;
  const todayIso = kyivToday(now);
  const tomorrowIso = kyivTomorrow(now);
  const nowMinutes = kyivMinutes(now);

  const { region, provider } = findProvider(regions, location?.region ?? null, location?.provider);
  const locationLabel =
    region && location ? t('today.location', { region: regionName(region, lang), queue: location.queue }) : null;
  const source = sourceLabel(provider, lang);
  const updatedIso = schedule.response?.updated_at ?? schedule.receivedAt;
  const updated = updatedIso ? fmtHm(Date.parse(updatedIso)) : null;
  const receivedAt = schedule.receivedAt ? fmtHm(Date.parse(schedule.receivedAt)) : null;

  const activeDayPick = useMemo(() => {
    if (segment === 'week') {
      const target = pickedWeekDate ?? todayIso;
      return { day: days.find((d) => d.date === target) ?? null, targetDate: target };
    }
    return pickDayForSegment(days, segment, now);
  }, [days, segment, pickedWeekDate, todayIso, now]);

  const activeDayIsLocal = isLocalDay(activeDayPick.day);
  const activeDayIsPhoto = activeDayPick.day?.kind === 'photo';
  const activeDayConflict = hasOfficialScheduleConflict(schedule.officialDays, activeDayPick.day);
  const allDaysManual = days.length > 0 && days.every((d) => isManualDay(d));
  const allDaysLocal = days.length > 0 && days.every((d) => isLocalDay(d));
  const allDaysPhoto = days.length > 0 && days.every((d) => d.kind === 'photo');
  const localFooterTime =
    activeDayIsLocal && activeDayPick.day ? fmtHm(Date.parse(activeDayPick.day.fetched_at)) : null;

  const historyDate =
    region?.coverage === 'auto' && !activeDayIsLocal && (segment !== 'week' || pickedWeekDate)
      ? activeDayPick.targetDate
      : null;
  const historyQuery = useScheduleHistory(location, historyDate);

  if (!location) {
    return (
      <Screen>
        <Text variant="h1" accessibilityRole="header">
          {t('tabs.schedule')}
        </Text>
        <FadeIn>
          <Card size="block">
            <Text variant="h2">{t('today.noLocationTitle')}</Text>
            <Text tone="text2">{t('today.noLocationBody')}</Text>
            <Button label={t('today.chooseLocation')} onPress={() => router.push('/onboarding')} style={styles.cta} />
          </Card>
        </FadeIn>
      </Screen>
    );
  }

  const showError = schedule.error !== null && !offline && !schedule.refreshing;

  const handleSegmentChange = (next: ScheduleSegment) => {
    setSegment(next);
    if (next !== 'week') setPickedWeekDate(null);
  };

  const handleSelectWeekDate = (date: string) => {
    if (date === todayIso) {
      setPickedWeekDate(null);
      setSegment('today');
    } else if (date === tomorrowIso) {
      setPickedWeekDate(null);
      setSegment('tomorrow');
    } else {
      setPickedWeekDate(date);
    }
  };

  return (
    <Screen wide>
      {offline ? (
        <OfflineBanner text={receivedAt ? t('network.offline', { time: receivedAt }) : t('network.offlineNoData')} />
      ) : null}

      <View style={styles.headerRow}>
        <View style={styles.titleBlock}>
          <Text variant="h1" accessibilityRole="header">
            {t('tabs.schedule')}
          </Text>
          {locationLabel ? (
            <Text variant="caption" tone="text2">
              {locationLabel}
            </Text>
          ) : null}
        </View>
        <Button
          variant="text"
          label={t('common.refresh')}
          onPress={schedule.refresh}
          busy={schedule.refreshing}
        />
      </View>

      {showError ? (
        <Banner
          tone="warning"
          title={t('today.errorTitle')}
          body={days.length > 0 ? t('today.errorBody') : t('today.errorNoData')}
          actionLabel={t('common.refresh')}
          onAction={schedule.refresh}
        />
      ) : null}

      <SegmentedControl<ScheduleSegment>
        accessibilityLabel={t('tabs.schedule')}
        value={segment}
        onChange={handleSegmentChange}
        segments={[
          { value: 'today', label: t('schedule.segmentToday') },
          { value: 'tomorrow', label: t('schedule.segmentTomorrow') },
          { value: 'week', label: t('schedule.segmentWeek') },
        ]}
      />

      {schedule.loading ? (
        <View style={styles.skeletons} aria-busy>
          <Skeleton height={120} rounded="card" />
          <Skeleton height={220} rounded="card" />
        </View>
      ) : segment === 'week' && !pickedWeekDate ? (
        <FadeIn key="week">
          <WeekScheduleView
            days={days}
            todayIso={todayIso}
            tomorrowIso={tomorrowIso}
            lang={lang}
            nowMinutes={nowMinutes}
            onSelectDate={handleSelectWeekDate}
          />
        </FadeIn>
      ) : (
        <FadeIn key={`day-${activeDayPick.targetDate}`} style={styles.dayWrap}>
          {segment === 'week' && pickedWeekDate ? (
            <Button
              variant="text"
              label={t('schedule.backToWeek')}
              onPress={() => setPickedWeekDate(null)}
              style={styles.cta}
            />
          ) : null}
          <DayScheduleView
            day={activeDayPick.day}
            targetDate={activeDayPick.targetDate}
            dayTitle={
              segment === 'today'
                ? t('schedule.segmentToday')
                : segment === 'tomorrow'
                  ? t('schedule.segmentTomorrow')
                  : formatShortDate(activeDayPick.targetDate, lang)
            }
            lang={lang}
            nowMinutes={activeDayPick.targetDate === todayIso ? nowMinutes : undefined}
            versions={historyQuery.data?.versions}
            onRefresh={schedule.refresh}
            refreshing={schedule.refreshing}
          />
        </FadeIn>
      )}

      {!demoActive && (segment !== 'week' || pickedWeekDate) && activeDayConflict ? (
        <FadeIn>
          <Banner
            tone="warning"
            title={t('schedule.manualDiffersTitle')}
            body={t('schedule.manualDiffersBody')}
            actionLabel={t('schedule.returnToOfficial')}
            onAction={() => removeManualDay(location, activeDayPick.targetDate)}
          />
        </FadeIn>
      ) : null}

      {!demoActive && (segment !== 'week' || pickedWeekDate) ? (
        <FadeIn delay={40}>
          <ManualScheduleCard
            key={activeDayPick.targetDate}
            location={location}
            targetDate={activeDayPick.targetDate}
            dayTitle={
              segment === 'today'
                ? t('schedule.segmentToday')
                : segment === 'tomorrow'
                  ? t('schedule.segmentTomorrow')
                  : formatShortDate(activeDayPick.targetDate, lang)
            }
            currentDay={activeDayPick.day}
            hasManualOverride={Boolean(manualByDate?.[activeDayPick.targetDate]) && activeDayIsLocal}
            onSave={(day) => saveManualDay(location, day)}
            onRemove={() => removeManualDay(location, activeDayPick.targetDate)}
          />
        </FadeIn>
      ) : null}

      {!demoActive ? (
        <FadeIn delay={80}>
          <PhotoScheduleCard
            location={location}
            offline={offline}
            onSaveDays={(photoDays) => photoDays.forEach((day) => saveManualDay(location, day))}
          />
        </FadeIn>
      ) : null}

      {(segment !== 'week' || pickedWeekDate) && localFooterTime ? (
        <Text variant="caption" tone="text2" tabular>
          {activeDayIsPhoto
            ? t('schedule.sourcePhoto', { time: localFooterTime })
            : t('schedule.sourceManual', { time: localFooterTime })}
        </Text>
      ) : segment === 'week' && !pickedWeekDate && allDaysLocal ? (
        <Text variant="caption" tone="text2">
          {allDaysPhoto
            ? t('schedule.sourcePhotoShort')
            : allDaysManual
              ? t('schedule.sourceManualShort')
              : t('schedule.sourceLocalShort')}
        </Text>
      ) : updated ? (
        <Text variant="caption" tone="text2" tabular>
          {source ? t('today.source', { source, time: updated }) : t('today.updatedAt', { time: updated })}
        </Text>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: space.sm,
  },
  titleBlock: { flex: 1, gap: space.xxs },
  cta: { alignSelf: 'flex-start' },
  skeletons: { gap: space.md },
  dayWrap: { gap: space.sm },
});
