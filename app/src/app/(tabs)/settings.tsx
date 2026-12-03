import Constants from 'expo-constants';
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Platform, StyleSheet, View } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { ListRow } from '@/components/ui/ListRow';
import { Screen } from '@/components/ui/Screen';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { Text } from '@/components/ui/Text';
import { cancelAllLocalNotifications, ensureLocalNotificationPermission } from '@/features/notifications/localScheduler';
import { disablePush, enablePush } from '@/features/notifications/pushManager';
import { findProvider, regionName, useRegions } from '@/features/schedule/sync/useRegions';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { PrivacyCard } from '@/features/settings/PrivacyCard';
import { useSettings, type Language, type ThemeMode } from '@/features/settings/store';
import { Icon } from '@/icons/Icon';
import { useInstallPrompt } from '@/pwa';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

type LeadChoice = '15' | '30' | '60';

export default function SettingsScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const { regions } = useRegions();
  const { canInstall, promptInstall } = useInstallPrompt();

  const language = useSettings((s) => s.language);
  const themeMode = useSettings((s) => s.themeMode);
  const regionId = useSettings((s) => s.region);
  const providerId = useSettings((s) => s.provider);
  const queue = useSettings((s) => s.queue);
  const address = useSettings((s) => s.address);
  const notifyLeadMinutes = useSettings((s) => s.notifyLeadMinutes);
  const notificationsEnabled = useSettings((s) => s.notificationsEnabled);
  const setLanguage = useSettings((s) => s.setLanguage);
  const setThemeMode = useSettings((s) => s.setThemeMode);
  const setNotifyLeadMinutes = useSettings((s) => s.setNotifyLeadMinutes);
  const setNotificationsEnabled = useSettings((s) => s.setNotificationsEnabled);

  const [showPrivacy, setShowPrivacy] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [notifyBusy, setNotifyBusy] = useState(false);
  const [notifyStatusKey, setNotifyStatusKey] = useState<string | null>(null);

  const { region, provider } = useMemo(
    () => findProvider(regions, regionId, providerId),
    [regions, regionId, providerId],
  );

  const locationValue = useMemo(() => {
    if (!region || !queue) return t('settings.locationUnset');
    const regName = regionName(region, language);
    return t('today.location', { region: regName, queue });
  }, [region, queue, language, t]);

  const locationDescription = useMemo(() => {
    if (address) return address;
    if (provider) return language === 'uk' ? provider.name_uk : provider.name_en;
    return undefined;
  }, [address, provider, language]);

  const leadValue: LeadChoice =
    notifyLeadMinutes <= 15 ? '15' : notifyLeadMinutes >= 60 ? '60' : '30';

  const version = Constants.expoConfig?.version ?? '0.1.0';

  const handleConfirmClear = async () => {
    setClearing(true);
    try {
      await clearAllUserData();
      setConfirmClear(false);
      router.replace('/onboarding');
    } finally {
      setClearing(false);
    }
  };

  const handleToggleNotifications = async () => {
    if (notificationsEnabled) {
      setNotifyBusy(true);
      try {
        await disablePush();
        await cancelAllLocalNotifications();
        setNotificationsEnabled(false);
        setNotifyStatusKey('settings.notificationsStatusOff');
      } finally {
        setNotifyBusy(false);
      }
      return;
    }

    if (!regionId || !queue) {
      setNotifyStatusKey('settings.notificationsNeedLocation');
      return;
    }

    setNotifyBusy(true);
    try {
      if (Platform.OS !== 'web') {
        const localPerm = await ensureLocalNotificationPermission();
        if (localPerm === 'denied') {
          setNotificationsEnabled(false);
          setNotifyStatusKey('settings.notificationsStatusDenied');
          return;
        }
        setNotificationsEnabled(true);
        const pushRes = await enablePush({
          region: regionId,
          queue,
          provider: providerId,
          lang: language,
          leadMinutes: notifyLeadMinutes,
        });
        setNotifyStatusKey(
          pushRes.status === 'subscribed'
            ? 'settings.notificationsStatusActive'
            : 'settings.notificationsStatusLocalOnly',
        );
        return;
      }

      const pushRes = await enablePush({
        region: regionId,
        queue,
        provider: providerId,
        lang: language,
        leadMinutes: notifyLeadMinutes,
      });
      if (pushRes.status === 'subscribed') {
        setNotificationsEnabled(true);
        setNotifyStatusKey('settings.notificationsStatusWebActive');
      } else if (pushRes.status === 'server_unconfigured') {
        setNotificationsEnabled(true);
        setNotifyStatusKey('settings.notificationsStatusWebPending');
      } else if (pushRes.status === 'denied') {
        setNotificationsEnabled(false);
        setNotifyStatusKey('settings.notificationsStatusDenied');
      } else if (pushRes.status === 'unsupported') {
        setNotificationsEnabled(false);
        setNotifyStatusKey('settings.notificationsStatusUnsupported');
      } else {
        setNotificationsEnabled(false);
        setNotifyStatusKey('today.errorNoData');
      }
    } finally {
      setNotifyBusy(false);
    }
  };

  const defaultActiveKey =
    Platform.OS === 'web'
      ? 'settings.notificationsStatusWebActive'
      : 'settings.notificationsStatusActive';

  const notificationStatusText = t(
    notifyStatusKey ??
      (notificationsEnabled ? defaultActiveKey : 'settings.notificationsStatusOff'),
  );

  return (
    <Screen>
      <Text variant="h1" accessibilityRole="header">
        {t('settings.title')}
      </Text>

      <Card>
        <ListRow
          label={t('settings.location')}
          value={locationValue}
          description={locationDescription}
          onPress={() => router.push('/onboarding?mode=change')}
          last
        />
      </Card>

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
            onChange={(val) => setNotifyLeadMinutes(Number(val))}
            segments={[
              { value: '15', label: t('settings.leadMinutesOption', { minutes: 15 }) },
              { value: '30', label: t('settings.leadMinutesOption', { minutes: 30 }) },
              { value: '60', label: t('settings.leadMinutesOption', { minutes: 60 }) },
            ]}
          />
        ) : null}
        <Button
          variant={notificationsEnabled ? 'secondary' : 'primary'}
          label={
            notificationsEnabled
              ? t('settings.notificationsDisable')
              : t('settings.notificationsEnable')
          }
          onPress={handleToggleNotifications}
          busy={notifyBusy}
          stretch
        />
        <Text variant="caption" tone="text2">
          {notificationStatusText}
        </Text>
        {Platform.OS === 'web' ? (
          <Text variant="caption" tone="text2">
            {t('settings.notificationsWebNote')}
          </Text>
        ) : null}
      </Card>

      <Card>
        <Text variant="bodyStrong">{t('settings.theme')}</Text>
        <SegmentedControl<ThemeMode>
          accessibilityLabel={t('settings.theme')}
          value={themeMode}
          onChange={setThemeMode}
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

      <Card>
        <Text variant="bodyStrong">{t('settings.language')}</Text>
        <SegmentedControl<Language>
          accessibilityLabel={t('settings.language')}
          value={language}
          onChange={setLanguage}
          segments={[
            { value: 'uk', label: t('settings.languageUk') },
            { value: 'en', label: t('settings.languageEn') },
          ]}
        />
      </Card>

      {canInstall ? (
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
      ) : null}

      <Card>
        <ListRow
          label={t('settings.privacy')}
          value={showPrivacy ? t('common.close') : t('settings.open')}
          onPress={() => setShowPrivacy((prev) => !prev)}
        />
        {showPrivacy ? <PrivacyCard /> : null}
        <ListRow
          label={t('settings.about')}
          value={version}
          description={t('settings.aboutBody')}
          last
        />
      </Card>

      <View style={styles.dangerBlock}>
        {confirmClear ? (
          <Banner
            tone="danger"
            showAlertIcon
            title={t('settings.clearDataConfirmTitle')}
            body={t('settings.clearDataConfirmBody')}
          >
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
        ) : (
          <Button
            variant="secondary"
            label={t('settings.clearData')}
            onPress={() => setConfirmClear(true)}
            stretch
          />
        )}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  dangerBlock: { gap: space.sm },
  confirmRow: { flexDirection: 'row', gap: space.sm, marginTop: space.xs },
  confirmBtn: { flex: 1 },
});
