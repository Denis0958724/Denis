import Constants from 'expo-constants';
import { router } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Modal, Platform, Pressable, StyleSheet, View, useColorScheme } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { staggerDelay } from '@/components/ui/fadeInPlan';
import { ListRow } from '@/components/ui/ListRow';
import { SAVING_FADE_MS, SavingOverlay, THEME_CROSSFADE_MS } from '@/components/ui/SavingOverlay';
import { Screen } from '@/components/ui/Screen';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { Text } from '@/components/ui/Text';
import { AccountCard } from '@/features/account/AccountCard';
import { cancelAllLocalNotifications, ensureLocalNotificationPermission } from '@/features/notifications/localScheduler';
import { disablePush, enablePush } from '@/features/notifications/pushManager';
import { findProvider, regionName, useRegions } from '@/features/schedule/sync/useRegions';
import { applySettingsDraft, type ApplyDeps, type SaveFailure } from '@/features/settings/applySettings';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { isDirty, normalizeDraft, useSettingsDraft, viewOf, type AppliedSettings } from '@/features/settings/draft';
import { PrivacyCard } from '@/features/settings/PrivacyCard';
import { useSettings, type Language, type ThemeMode } from '@/features/settings/store';
import { Icon } from '@/icons/Icon';
import { useInstallPrompt } from '@/pwa';
import { resolveScheme } from '@/theme/scheme';
import { startThemeCrossfade } from '@/theme/themeCrossfade';
import { useTheme } from '@/theme/ThemeProvider';
import type { ColorTokens } from '@/theme/tokens';
import { layout, radius, space } from '@/theme/tokens';
import { useReducedMotion } from '@/theme/useReducedMotion';

type LeadChoice = '15' | '30' | '60';
type Phase = 'idle' | 'saving' | 'closing';

/** How long the saved notice stays (6-8 s is for change notices; this one only confirms an action). */
const SAVED_NOTICE_MS = 3000;

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

// Words for each kind of failure; the notice shows one of them after "other settings are saved".
const SAVE_FAILURE_KEYS = {
  subscribe: 'settings.saveFlow.saveFailedReason.subscribe',
  unsubscribe: 'settings.saveFlow.saveFailedReason.unsubscribe',
  network: 'settings.saveFlow.saveFailedReason.network',
  other: 'settings.saveFlow.saveFailedReason.other',
} as const satisfies Record<SaveFailure, string>;

function useApplied(): AppliedSettings {
  const themeMode = useSettings((s) => s.themeMode);
  const language = useSettings((s) => s.language);
  const notifyLeadMinutes = useSettings((s) => s.notifyLeadMinutes);
  const notificationsEnabled = useSettings((s) => s.notificationsEnabled);
  const region = useSettings((s) => s.region);
  const queue = useSettings((s) => s.queue);
  const provider = useSettings((s) => s.provider);
  const address = useSettings((s) => s.address);
  const buildingId = useSettings((s) => s.buildingId);
  return useMemo(
    () => ({ themeMode, language, notifyLeadMinutes, notificationsEnabled, region, queue, provider, address, buildingId }),
    [themeMode, language, notifyLeadMinutes, notificationsEnabled, region, queue, provider, address, buildingId],
  );
}

function applyDeps(): ApplyDeps {
  const s = useSettings.getState();
  return {
    platform: Platform.OS === 'web' ? 'web' : 'native',
    setLocation: s.setLocation,
    setNotifyLeadMinutes: s.setNotifyLeadMinutes,
    setLanguage: s.setLanguage,
    setThemeMode: s.setThemeMode,
    setNotificationsEnabled: s.setNotificationsEnabled,
    enablePush: (params) => enablePush(params),
    disablePush,
    cancelAllLocalNotifications,
    ensureLocalPermission: ensureLocalNotificationPermission,
  };
}

export default function SettingsScreen() {
  const { t } = useTranslation();
  const { colors, scheme } = useTheme();
  const system = useColorScheme();
  const reduced = useReducedMotion();
  const { regions } = useRegions();
  const { canInstall, iosInstallHint, promptInstall } = useInstallPrompt();

  const applied = useApplied();
  const draft = useSettingsDraft((s) => s.draft);
  const patch = useSettingsDraft((s) => s.patch);
  const replaceDraft = useSettingsDraft((s) => s.replace);
  const clearDraft = useSettingsDraft((s) => s.clear);
  const setDirtyFlag = useSettingsDraft((s) => s.setDirty);
  const pendingLeave = useSettingsDraft((s) => s.pendingLeave);
  const setPendingLeave = useSettingsDraft((s) => s.setPendingLeave);

  const view = useMemo(() => viewOf(draft, applied), [draft, applied]);
  const dirty = useMemo(() => isDirty(draft, applied), [draft, applied]);

  const [showPrivacy, setShowPrivacy] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [notifyStatusKey, setNotifyStatusKey] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>('idle');
  const [overlayLabel, setOverlayLabel] = useState('');
  const [fromColors, setFromColors] = useState<ColorTokens>(colors);
  const [savedNotice, setSavedNotice] = useState(false);
  const [saveError, setSaveError] = useState<SaveFailure | null>(null);
  const afterSave = useRef<{ ok: boolean; leaveTo: string | null }>({ ok: true, leaveTo: null });

  // The tab bar asks before leaving only while there is something unsaved.
  useEffect(() => {
    setDirtyFlag(dirty);
  }, [dirty, setDirtyFlag]);

  // Closing or reloading the web page with unsaved changes gets the browser's own question.
  useEffect(() => {
    if (Platform.OS !== 'web' || typeof window === 'undefined' || !dirty) return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', onBeforeUnload);
    return () => window.removeEventListener('beforeunload', onBeforeUnload);
  }, [dirty]);

  useEffect(() => {
    if (!savedNotice) return;
    const timer = setTimeout(() => setSavedNotice(false), SAVED_NOTICE_MS);
    return () => clearTimeout(timer);
  }, [savedNotice]);

  const { region, provider } = useMemo(
    () => findProvider(regions, view.region, view.provider),
    [regions, view.region, view.provider],
  );

  const locationValue = useMemo(() => {
    if (!region || !view.queue) return t('settings.locationUnset');
    return t('today.location', { region: regionName(region, applied.language), queue: view.queue });
  }, [region, view.queue, applied.language, t]);

  const locationDescription = useMemo(() => {
    if (view.address) return view.address;
    if (provider) return applied.language === 'uk' ? provider.name_uk : provider.name_en;
    return undefined;
  }, [view.address, provider, applied.language]);

  const leadValue: LeadChoice =
    view.notifyLeadMinutes <= 15 ? '15' : view.notifyLeadMinutes >= 60 ? '60' : '30';

  const version = Constants.expoConfig?.version ?? '0.1.0';

  const save = useCallback(
    async (opts: { forcePush?: boolean; leaveTo?: string | null } = {}) => {
      if (phase !== 'idle') return;
      setSavedNotice(false);
      setSaveError(null);
      setPendingLeave(null);
      setOverlayLabel(t('settings.saveFlow.saving'));
      setFromColors(colors);
      setPhase('saving');
      const started = Date.now();
      if (!reduced) await wait(SAVING_FADE_MS);

      const draftNow = useSettingsDraft.getState().draft;
      const appliedNow = applied;
      const nextScheme = resolveScheme(
        viewOf(draftNow, appliedNow).themeMode,
        system === 'dark' || system === 'light' ? system : null,
        new Date(),
      );
      const stopCrossfade = startThemeCrossfade(nextScheme !== scheme && !reduced ? THEME_CROSSFADE_MS : 0);

      const res = await applySettingsDraft(draftNow, appliedNow, applyDeps(), { forcePush: opts.forcePush });
      if (res.notifyStatusKey) setNotifyStatusKey(res.notifyStatusKey);
      if (res.ok) {
        clearDraft();
      } else {
        // Local settings are applied; keep only what still differs (the notifications part) for the retry.
        replaceDraft(normalizeDraft(draftNow, appliedSnapshot()));
      }

      if (!reduced) {
        const minimum = SAVING_FADE_MS + THEME_CROSSFADE_MS;
        const elapsed = Date.now() - started;
        if (elapsed < minimum) await wait(minimum - elapsed);
      }
      stopCrossfade();
      afterSave.current = { ok: res.ok, leaveTo: res.ok ? (opts.leaveTo ?? null) : null };
      if (!res.ok) setSaveError(res.failure);
      setPhase('closing');
    },
    [phase, t, colors, reduced, applied, system, scheme, clearDraft, replaceDraft, setPendingLeave],
  );

  const onOverlayHidden = useCallback(() => {
    setPhase('idle');
    const { ok, leaveTo } = afterSave.current;
    if (ok && leaveTo) {
      router.navigate(`/${leaveTo}` as never);
      return;
    }
    if (ok) setSavedNotice(true);
  }, []);

  const discardAndLeave = () => {
    const target = pendingLeave;
    clearDraft();
    if (target) router.navigate(`/${target}` as never);
  };

  const handleConfirmClear = async () => {
    setClearing(true);
    try {
      await clearAllUserData();
      clearDraft();
      setConfirmClear(false);
      router.replace('/onboarding');
    } finally {
      setClearing(false);
    }
  };

  const defaultActiveKey =
    Platform.OS === 'web' ? 'settings.notificationsStatusWebActive' : 'settings.notificationsStatusActive';
  // While the switch is changed but not saved, the sticky save bar already says the change waits for Save,
  // so the card shows no status line instead of a second copy of that hint or a status that is about to change.
  const notificationsPending =
    draft.notificationsEnabled !== undefined && draft.notificationsEnabled !== applied.notificationsEnabled;
  const statusKey = notifyStatusKey ?? (applied.notificationsEnabled ? defaultActiveKey : 'settings.notificationsStatusOff');
  // On an iPhone that has not installed the app, "this browser does not support push" is not the whole
  // truth: push works there once the app is on the Home Screen (iOS 16.4+), so say that instead (T-125).
  const notificationStatusText = notificationsPending
    ? null
    : t(
        iosInstallHint && statusKey === 'settings.notificationsStatusUnsupported'
          ? 'settings.notificationsStatusIosInstall'
          : statusKey,
      );

  return (
    <View style={styles.root}>
      <Screen>
        <Text variant="h1" accessibilityRole="header">
          {t('settings.title')}
        </Text>

        {saveError !== null ? (
          <FadeIn>
            <Banner
              tone="warning"
              title={t('settings.saveFlow.saveFailedTitle')}
              body={t('settings.saveFlow.saveFailedBody', { reason: t(SAVE_FAILURE_KEYS[saveError]) })}
              actionLabel={t('settings.saveFlow.retry')}
              onAction={() => {
                save({ forcePush: true }).catch(() => undefined);
              }}
              onDismiss={() => setSaveError(null)}
            />
          </FadeIn>
        ) : null}

        <FadeIn delay={staggerDelay(0)}>
          <Card>
            <ListRow
              label={t('settings.location')}
              value={locationValue}
              description={locationDescription}
              onPress={() => router.push('/onboarding?mode=change')}
              last
            />
          </Card>
        </FadeIn>

        <FadeIn delay={staggerDelay(1)}>
          <Card>
          <ListRow
            label={t('settings.notifications')}
            description={Platform.OS === 'web' ? undefined : t('settings.notificationsLeadHint')}
            leading={<Icon name="bell" size={20} color={colors.text2} />}
            last
          />
          {Platform.OS !== 'web' ? (
            <SegmentedControl<LeadChoice>
              accessibilityLabel={t('settings.notifications')}
              value={leadValue}
              onChange={(val) => patch({ notifyLeadMinutes: Number(val) })}
              segments={[
                { value: '15', label: t('settings.leadMinutesOption', { minutes: 15 }) },
                { value: '30', label: t('settings.leadMinutesOption', { minutes: 30 }) },
                { value: '60', label: t('settings.leadMinutesOption', { minutes: 60 }) },
              ]}
            />
          ) : null}
          <Button
            variant={view.notificationsEnabled ? 'secondary' : 'primary'}
            label={view.notificationsEnabled ? t('settings.notificationsDisable') : t('settings.notificationsEnable')}
            onPress={() => patch({ notificationsEnabled: !view.notificationsEnabled })}
            stretch
          />
          {notificationStatusText !== null ? (
            <Text variant="caption" tone="text2">
              {notificationStatusText}
            </Text>
          ) : null}
          {Platform.OS === 'web' ? (
            <Text variant="caption" tone="text2">
              {t('settings.notificationsWebNote')}
            </Text>
          ) : null}
          </Card>
        </FadeIn>

        <FadeIn delay={staggerDelay(2)}>
          <Card>
            <Text variant="bodyStrong">{t('settings.theme')}</Text>
            <SegmentedControl<ThemeMode>
              accessibilityLabel={t('settings.theme')}
              value={view.themeMode}
              onChange={(themeMode) => patch({ themeMode })}
              segments={[
                { value: 'auto', label: t('settings.themeAutoShort') },
                { value: 'light', label: t('settings.themeLight') },
                { value: 'dark', label: t('settings.themeDark') },
              ]}
            />
            <Text variant="caption" tone="text2">
              {t('settings.themeAutoHint')}
            </Text>
          </Card>
        </FadeIn>

        <FadeIn delay={staggerDelay(3)}>
          <Card>
            <Text variant="bodyStrong">{t('settings.language')}</Text>
            <SegmentedControl<Language>
              accessibilityLabel={t('settings.language')}
              value={view.language}
              onChange={(language) => patch({ language })}
              segments={[
                { value: 'uk', label: t('settings.languageUk') },
                { value: 'en', label: t('settings.languageEn') },
              ]}
            />
          </Card>
        </FadeIn>

        {canInstall ? (
          <FadeIn delay={staggerDelay(4)}>
            <Card>
              <ListRow
                label={t('settings.installApp')}
                description={t('settings.installAppHint')}
                onPress={() => {
                  promptInstall().catch(() => undefined);
                }}
                last
              />
            </Card>
          </FadeIn>
        ) : iosInstallHint ? (
          <FadeIn delay={staggerDelay(4)}>
            <Card>
              <ListRow label={t('settings.installApp')} description={t('settings.installIosHint')} last />
            </Card>
          </FadeIn>
        ) : null}

        <FadeIn delay={staggerDelay(4)}>
          <AccountCard />
        </FadeIn>

        <FadeIn delay={staggerDelay(4)}>
          <Card>
            <ListRow
              label={t('settings.privacy')}
              value={showPrivacy ? t('common.close') : t('settings.open')}
              onPress={() => setShowPrivacy((prev) => !prev)}
            />
            {showPrivacy ? (
              <FadeIn>
                <PrivacyCard />
              </FadeIn>
            ) : null}
            <ListRow label={t('settings.about')} value={version} description={t('settings.aboutBody')} last />
          </Card>
        </FadeIn>

        <View style={styles.dangerBlock}>
          {confirmClear ? (
            <FadeIn>
              <Banner tone="danger" title={t('settings.clearDataConfirmTitle')} body={t('settings.clearDataConfirmBody')}>
                <View style={styles.confirmRow}>
                  <Button
                    variant="secondary"
                    label={t('common.cancel')}
                    onPress={() => setConfirmClear(false)}
                    disabled={clearing}
                    style={styles.confirmBtn}
                  />
                  <Button
                    variant="primary"
                    label={t('settings.clearDataConfirmAction')}
                    onPress={handleConfirmClear}
                    busy={clearing}
                    style={styles.confirmBtn}
                  />
                </View>
              </Banner>
            </FadeIn>
          ) : (
            <Button variant="secondary" label={t('settings.clearData')} onPress={() => setConfirmClear(true)} stretch />
          )}
        </View>
      </Screen>

      <View style={[styles.saveBar, { backgroundColor: colors.surface, borderTopColor: colors.border }]}>
        <View style={styles.saveInner}>
          {savedNotice ? (
            <FadeIn>
              <Banner tone="neutral" title={t('settings.saveFlow.saved')} onDismiss={() => setSavedNotice(false)} />
            </FadeIn>
          ) : dirty ? (
            <Text variant="caption" tone="text2">
              {t('settings.saveFlow.pendingHint')}
            </Text>
          ) : null}
          <Button
            variant="primary"
            label={t('settings.saveFlow.save')}
            onPress={() => {
              save().catch(() => undefined);
            }}
            disabled={!dirty || phase !== 'idle'}
            stretch
          />
        </View>
      </View>

      <Modal
        transparent
        visible={pendingLeave !== null && dirty && phase === 'idle'}
        animationType="none"
        onRequestClose={() => setPendingLeave(null)}
      >
        <Pressable
          style={[styles.dialogBackdrop, { backgroundColor: `${colors.bg}cc` }]}
          onPress={() => setPendingLeave(null)}
          accessibilityLabel={t('common.close')}
        >
          <Pressable
            style={[styles.dialog, { backgroundColor: colors.surface, borderColor: colors.border }]}
            onPress={() => undefined}
            accessibilityLabel={t('settings.saveFlow.unsavedTitle')}
          >
            <Text variant="bodyStrong">{t('settings.saveFlow.unsavedTitle')}</Text>
            <Text variant="caption" tone="text2">
              {t('settings.saveFlow.unsavedBody')}
            </Text>
            <View style={styles.confirmRow}>
              <Button variant="secondary" label={t('settings.saveFlow.unsavedDiscard')} onPress={discardAndLeave} style={styles.confirmBtn} />
              <Button
                variant="primary"
                label={t('settings.saveFlow.unsavedSave')}
                onPress={() => {
                  save({ leaveTo: pendingLeave }).catch(() => undefined);
                }}
                style={styles.confirmBtn}
              />
            </View>
          </Pressable>
        </Pressable>
      </Modal>

      <SavingOverlay
        visible={phase === 'saving'}
        label={overlayLabel}
        fromColors={fromColors}
        toColors={colors}
        reducedMotion={reduced}
        onHidden={onOverlayHidden}
      />
    </View>
  );
}

/** The applied settings outside React, for the moment right after saving. */
function appliedSnapshot(): AppliedSettings {
  const s = useSettings.getState();
  return {
    themeMode: s.themeMode,
    language: s.language,
    notifyLeadMinutes: s.notifyLeadMinutes,
    notificationsEnabled: s.notificationsEnabled,
    region: s.region,
    queue: s.queue,
    provider: s.provider,
    address: s.address,
    buildingId: s.buildingId,
  };
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  dangerBlock: { gap: space.sm },
  confirmRow: { flexDirection: 'row', gap: space.sm, marginTop: space.xs },
  confirmBtn: { flex: 1 },
  saveBar: { borderTopWidth: 1, paddingVertical: space.sm, paddingHorizontal: space.md },
  saveInner: { width: '100%', maxWidth: layout.maxContentWidth, alignSelf: 'center', gap: space.xs },
  dialogBackdrop: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: space.md },
  dialog: {
    width: '100%',
    maxWidth: 420,
    borderWidth: 1,
    borderRadius: radius.card,
    padding: space.md,
    gap: space.sm,
    boxShadow: '0px 2px 8px rgba(0, 0, 0, 0.08)',
  },
});
