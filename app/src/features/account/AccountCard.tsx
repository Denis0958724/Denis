// Calm optional Google sign-in and cloud sync card for Settings (T-151).
// Follows prompts/02_ДИЗАЙН.md: no emojis, no exclamation marks, radius <= 3 px, honest copy.

import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import { useDemoStore } from '@/demo/store';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { formatTime } from '@/i18n/format';
import { space } from '@/theme/tokens';

import type { AccountErrorCode } from './backend';
import { useAccount } from './store';

const ERROR_KEYS: Record<AccountErrorCode, string> = {
  unconfigured: 'settings.account.notConfigured',
  unsupported_platform: 'settings.account.errorUnsupportedPlatform',
  popup_closed: 'settings.account.errorGeneric',
  popup_blocked: 'settings.account.errorPopupBlocked',
  unauthorized_domain: 'settings.account.errorDomain',
  offline: 'settings.account.errorOffline',
  permission_denied: 'settings.account.errorPermission',
  requires_recent_login: 'settings.account.errorRecentLogin',
  unknown: 'settings.account.errorGeneric',
};

export function AccountCard() {
  const { t } = useTranslation();
  const demoActive = useDemoStore((s) => s.active);
  const status = useAccount((s) => s.status);
  const user = useAccount((s) => s.user);
  const syncState = useAccount((s) => s.syncState);
  const lastSyncedAt = useAccount((s) => s.lastSyncedAt);
  const errorCode = useAccount((s) => s.errorCode);
  const init = useAccount((s) => s.init);
  const signIn = useAccount((s) => s.signIn);
  const signOut = useAccount((s) => s.signOut);
  const syncNow = useAccount((s) => s.syncNow);
  const deleteAccountAndCloudData = useAccount((s) => s.deleteAccountAndCloudData);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    init();
  }, [init]);

  async function handleConfirmDeleteAccount() {
    setDeleting(true);
    try {
      const ok = await deleteAccountAndCloudData();
      if (ok) {
        setConfirmDelete(false);
        await clearAllUserData();
      }
    } finally {
      setDeleting(false);
    }
  }

  const syncedTime = lastSyncedAt ? formatTime(new Date(lastSyncedAt)) : null;

  return (
    <Card>
      <Text variant="bodyStrong">{t('settings.account.title')}</Text>

      {demoActive ? (
        <Text variant="caption" tone="text2">
          {t('settings.account.demoDisabled')}
        </Text>
      ) : status === 'unconfigured' ? (
        <Text variant="caption" tone="text2">
          {t('settings.account.notConfigured')}
        </Text>
      ) : status === 'signed_in' && user ? (
        <>
          <Text variant="body">{user.displayName ?? user.email ?? t('settings.account.signedInFallback')}</Text>
          {user.displayName && user.email ? (
            <Text variant="caption" tone="text2">
              {user.email}
            </Text>
          ) : null}
          <Text variant="caption" tone="text2" tabular>
            {syncState === 'syncing'
              ? t('settings.account.syncing')
              : syncState === 'offline'
                ? t('settings.account.offlinePending')
                : syncedTime
                  ? t('settings.account.syncedAt', { time: syncedTime })
                  : t('settings.account.syncedReady')}
          </Text>
          <Text variant="caption" tone="text2">
            {t('settings.account.addressLocalNote')}
          </Text>
          {errorCode && errorCode !== 'offline' ? (
            <Banner tone="warning" title={t(ERROR_KEYS[errorCode])} />
          ) : null}
          <View style={styles.actions}>
            <Button
              variant="secondary"
              label={t('settings.account.syncNow')}
              onPress={() => {
                syncNow().catch(() => undefined);
              }}
              busy={syncState === 'syncing'}
              style={styles.actionBtn}
            />
            <Button
              variant="text"
              label={t('settings.account.signOut')}
              onPress={() => {
                setConfirmDelete(false);
                signOut().catch(() => undefined);
              }}
              disabled={syncState === 'syncing' || deleting}
            />
          </View>
          {confirmDelete ? (
            <Banner
              tone="danger"
              title={t('settings.account.deleteConfirmTitle')}
              body={t('settings.account.deleteConfirmBody')}
            >
              <View style={styles.actions}>
                <Button
                  variant="secondary"
                  label={t('common.cancel')}
                  onPress={() => setConfirmDelete(false)}
                  disabled={deleting}
                  style={styles.actionBtn}
                />
                <Button
                  variant="primary"
                  label={t('settings.account.deleteConfirmAction')}
                  onPress={() => {
                    handleConfirmDeleteAccount().catch(() => undefined);
                  }}
                  busy={deleting}
                  style={styles.actionBtn}
                />
              </View>
            </Banner>
          ) : (
            <Button
              variant="text"
              label={t('settings.account.deleteAccount')}
              onPress={() => setConfirmDelete(true)}
              disabled={syncState === 'syncing'}
            />
          )}
        </>
      ) : (
        <>
          <Text variant="caption" tone="text2">
            {t('settings.account.body')}
          </Text>
          {errorCode ? <Banner tone="warning" title={t(ERROR_KEYS[errorCode])} /> : null}
          <Button
            variant="secondary"
            label={t('settings.account.signInGoogle')}
            onPress={() => {
              signIn().catch(() => undefined);
            }}
            busy={status === 'signing_in'}
            stretch
          />
        </>
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  actions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: space.sm,
  },
  actionBtn: {
    flexGrow: 1,
  },
});
