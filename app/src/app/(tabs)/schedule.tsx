import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/ui/Screen';
import { Text } from '@/components/ui/Text';

export default function ScheduleScreen() {
  const { t } = useTranslation();
  return (
    <Screen wide>
      <Text variant="h1" accessibilityRole="header">
        {t('tabs.schedule')}
      </Text>
      <Text tone="text2">{t('stub.inProgress')}</Text>
    </Screen>
  );
}
