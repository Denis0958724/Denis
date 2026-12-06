import { router } from 'expo-router';
import { useEffect, useMemo } from 'react';
import { StyleSheet, View, useWindowDimensions } from 'react-native';
import { useTranslation } from 'react-i18next';

import { NetworkError } from '@/api/client';
import { Banner, OfflineBanner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { Screen } from '@/components/ui/Screen';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { useDevices } from '@/features/devices/store';
import { useIsOffline } from '@/features/network/useNetwork';
import { hasOfficialScheduleConflict, isLocalDay, isManualDay } from '@/features/schedule/manual/manualSchedule';
import { useManualSchedules } from '@/features/schedule/manual/store';
import { findProvider, regionName, sourceLabel, useRegions } from '@/features/schedule/sync/useRegions';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import { ActionsCard } from '@/features/today/ActionsCard';
import { useDoneMarks } from '@/features/today/doneStore';
import { OutageReportCard } from '@/features/today/OutageReportCard';
import { primaryOutageSourceLabel, resolvePlanOutageOptions } from '@/features/today/outageState';
import { StatusBlock } from '@/features/today/StatusBlock';
import { kyivMinutes, kyivToday } from '@/features/today/time';
import { useMinuteNow } from '@/features/today/useNow';
import { useOutageStatus } from '@/features/today/useOutageStatus';
import { usePlan } from '@/features/today/usePlan';
import { fmtHm, getPowerStatus } from '@/planner';
import { layout, radius, space } from '@/theme/tokens';

const CHANGED_BANNER_MS = 12 * 3_600_000;

export default function TodayScreen() {
  const { t } = useTranslation();
  const lang = useSettings((s) => s.language);
  const now = useMinuteNow();
  const offline = useIsOffline();
  const schedule = useSchedule();
  const { regions } = useRegions();
  const devices = useDevices((s) => s.devices);
  const removeManualDay = useManualSchedules((s) => s.removeDay);
  const pruneMarks = useDoneMarks((s) => s.prune);
  const { width } = useWindowDimensions();
  const twoColumns = width >= layout.tabletBreakpoint;

  useEffect(() => {
    pruneMarks(Date.now());
  }, [pruneMarks]);

  const { days, location } = schedule;
  const outage = useOutageStatus(location, now);
  const planOpts = useMemo(
    () => resolvePlanOutageOptions(outage.data, outage.localReport),
    [outage.data, outage.localReport],
  );
  const today = kyivToday(now);
  const todayDay = useMemo(() => days.find((d) => d.date === today) ?? null, [days, today]);
  const status = useMemo(() => getPowerStatus(days, now), [days, now]);
  const plan = usePlan(days, now, planOpts);

  const { region, provider } = findProvider(regions, location?.region ?? null, location?.provider);
  const locationLabel =
    region && location ? t('today.location', { region: regionName(region, lang), queue: location.queue }) : null;
  const source = sourceLabel(provider, lang);
  const updatedIso = schedule.response?.updated_at ?? schedule.receivedAt;
  const updated = updatedIso ? fmtHm(Date.parse(updatedIso)) : null;
  const receivedAt = schedule.receivedAt ? fmtHm(Date.parse(schedule.receivedAt)) : null;
  const openSchedule = () => router.push('/schedule');
  const openDevices = () => router.push('/devices');

  if (!location) {
    return (
      <Screen>
        <Card size="block">
          <Text variant="h2">{t('today.noLocationTitle')}</Text>
          <Text tone="text2">{t('today.noLocationBody')}</Text>
          <Button label={t('today.chooseLocation')} onPress={() => router.push('/onboarding')} style={styles.cta} />
        </Card>
      </Screen>
    );
  }

  const showError = schedule.error !== null && !offline && !schedule.refreshing;
  const todayIsManual = isManualDay(todayDay);
  const todayIsLocal = isLocalDay(todayDay);
  const todayIsPhoto = todayDay?.kind === 'photo';
  const todayManualConflict = hasOfficialScheduleConflict(schedule.officialDays, todayDay);
  const todayLocalTime = todayIsLocal && todayDay ? fmtHm(Date.parse(todayDay.fetched_at)) : null;
  const changedAt = !todayIsLocal && todayDay?.changed_at ? Date.parse(todayDay.changed_at) : null;
  const noDataForToday = !schedule.loading && !todayDay;
  const outageSource = primaryOutageSourceLabel(outage.data, lang);
  const isEmergencyDay = todayDay?.status === 'emergency';

  const banners = (
    <>
      {isEmergencyDay ? (
        <Banner tone="danger" title={t('today.emergencyTitle')} body={t('today.emergencyBody')} />
      ) : null}
      {!isEmergencyDay && outage.data?.state === 'confirmed' ? (
        <Banner
          tone="danger"
          title={t('today.emergencyTitle')}
          body={
            outageSource
              ? t('today.outageConfirmedSource', { source: outageSource })
              : t('today.emergencyBody')
          }
        />
      ) : null}
      {!isEmergencyDay && outage.data?.state === 'suspected' ? (
        <Banner tone="warning" title={t('today.outageSuspectedTitle')} body={t('today.outageSuspectedBody')} />
      ) : null}
      {!isEmergencyDay && outage.data?.alert_active && outage.data.state === 'none' ? (
        <Banner tone="warning" title={t('today.airAlertTitle')} body={t('today.airAlertBody')} />
      ) : null}
      {todayDay?.status === 'waiting' ? (
        <Banner title={t('today.waitingTitle')} body={t('today.waitingBody')} />
      ) : null}
      {todayManualConflict ? (
        <Banner
          tone="warning"
          title={t('schedule.manualDiffersTitle')}
          body={t('schedule.manualDiffersBody')}
          actionLabel={t('schedule.returnToOfficial')}
          onAction={() => removeManualDay(location, today)}
        />
      ) : null}
      {todayDay?.status === 'schedule' && changedAt !== null && now - changedAt < CHANGED_BANNER_MS ? (
        <Banner
          tone="warning"
          title={t(kyivToday(changedAt) === today ? 'today.changedTitle' : 'today.changedTitleYesterday', {
            time: fmtHm(changedAt),
          })}
          body={t('today.changedBody')}
          actionLabel={t('today.openSchedule')}
          onAction={openSchedule}
        />
      ) : null}
      {showError ? (
        <Banner
          tone="warning"
          title={t('today.errorTitle')}
          body={days.length > 0 ? t('today.errorBody') : t('today.errorNoData')}
          actionLabel={t('common.refresh')}
          onAction={schedule.refresh}
        />
      ) : null}
      {noDataForToday && !showError && !(schedule.error instanceof NetworkError && days.length === 0) ? (
        <Banner title={t('today.noData')} body={t('today.noDataBody')} />
      ) : null}
    </>
  );

  const statusColumn = schedule.loading ? (
    <View style={[styles.skeletonBlock]} aria-busy>
      <Skeleton height={34} width="55%" />
      <Skeleton height={60} width="40%" />
      <Skeleton height={44} rounded="sm" />
    </View>
  ) : (
    <StatusBlock
      status={status}
      now={now}
      nowMinutes={kyivMinutes(now)}
      todaySlots={todayDay?.status === 'schedule' ? todayDay.slots : []}
      locationLabel={locationLabel}
      lang={lang}
      isManual={todayIsManual}
      localReport={
        outage.localReport && outage.localReportAt
          ? { state: outage.localReport, at: outage.localReportAt }
          : null
      }
      onOpenSchedule={openSchedule}
    />
  );

  const actionsColumn = (
    <>
      <FadeIn delay={60}>
        <ActionsCard plan={plan} devices={devices} now={now} lang={lang} onAddDevice={openDevices} />
      </FadeIn>
      {outage.canReport ? (
        <FadeIn delay={120}>
          <OutageReportCard
            offline={offline}
            feedback={outage.feedback}
            localReport={outage.localReport}
            localReportAt={outage.localReportAt}
            onReport={outage.report}
            onClear={outage.clearLocalReport}
          />
        </FadeIn>
      ) : null}
    </>
  );

  return (
    <View style={styles.root}>
      <Screen wide={twoColumns}>
        {offline ? (
          <OfflineBanner text={receivedAt ? t('network.offline', { time: receivedAt }) : t('network.offlineNoData')} />
        ) : null}
        {banners}
        {twoColumns ? (
          <View style={styles.columns}>
            <View style={styles.column}>
              <FadeIn>{statusColumn}</FadeIn>
            </View>
            <View style={styles.column}>{actionsColumn}</View>
          </View>
        ) : (
          <>
            <FadeIn>{statusColumn}</FadeIn>
            {actionsColumn}
          </>
        )}
        {todayLocalTime ? (
          <Text variant="caption" tone="text2" tabular>
            {todayIsPhoto
              ? t('schedule.sourcePhoto', { time: todayLocalTime })
              : t('schedule.sourceManual', { time: todayLocalTime })}
          </Text>
        ) : updated ? (
          <Text variant="caption" tone="text2" tabular>
            {source ? t('today.source', { source, time: updated }) : t('today.updatedAt', { time: updated })}
          </Text>
        ) : null}
      </Screen>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  cta: { alignSelf: 'flex-start' },
  columns: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  column: { flex: 1, gap: space.md },
  skeletonBlock: { gap: space.sm, padding: space.xl, borderRadius: radius.block },
});
