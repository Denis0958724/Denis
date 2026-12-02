import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/ui/Screen';
import { Text } from '@/components/ui/Text';

export default function TodayScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <Text variant="h1" accessibilityRole="header">
        {t('tabs.today')}
      </Text>
      <Text tone="text2">{t('stub.inProgress')}</Text>
    </Screen>
  );
}
