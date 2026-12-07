import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import { space } from '@/theme/tokens';

/** Concise privacy summary matching docs/PRIVACY.md (no third-party analytics, no address storage on server). */
export function PrivacyCard() {
  const { t } = useTranslation();

  const items: { titleKey: string; bodyKey: string }[] = [
    { titleKey: 'settings.privacyOnDeviceTitle', bodyKey: 'settings.privacyOnDeviceBody' },
    { titleKey: 'settings.privacyServerTitle', bodyKey: 'settings.privacyServerBody' },
    { titleKey: 'settings.privacyAddressTitle', bodyKey: 'settings.privacyAddressBody' },
    { titleKey: 'settings.privacyPushTitle', bodyKey: 'settings.privacyPushBody' },
    { titleKey: 'settings.privacyNotificationsTitle', bodyKey: 'settings.privacyNotificationsBody' },
    // Same as docs/PRIVACY.md v3 (T-018c): server photo recognition only by a tap, and the power reports.
    { titleKey: 'settings.privacyPhotoTitle', bodyKey: 'settings.privacyPhotoBody' },
    { titleKey: 'settings.privacyReportsTitle', bodyKey: 'settings.privacyReportsBody' },
    { titleKey: 'settings.privacyAccountTitle', bodyKey: 'settings.privacyAccountBody' },
    { titleKey: 'settings.privacyDeleteTitle', bodyKey: 'settings.privacyDeleteBody' },
  ];

  return (
    <Card tone="surface2" style={styles.card}>
      <Text variant="bodyStrong">{t('settings.privacySummary')}</Text>
      {items.map((item) => (
        <View key={item.titleKey} style={styles.section}>
          <Text variant="caption" tone="text">
            {t(item.titleKey)}
          </Text>
          <Text variant="caption" tone="text2">
            {t(item.bodyKey)}
          </Text>
        </View>
      ))}
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { gap: space.sm },
  section: { gap: space.xxs },
});
