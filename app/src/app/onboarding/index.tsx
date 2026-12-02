import { router } from 'expo-router';
import { Pressable, StyleSheet } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/ui/Screen';
import { Text } from '@/components/ui/Text';
import { useSettings } from '@/features/settings/store';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

export default function OnboardingStart() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const completeOnboarding = useSettings((s) => s.completeOnboarding);

  return (
    <Screen>
      <Text variant="h1" accessibilityRole="header">
        {t('app.name')}
      </Text>
      <Text tone="text2">{t('stub.inProgress')}</Text>
      <Pressable
        accessibilityRole="button"
        onPress={() => {
          completeOnboarding();
          router.replace('/today');
        }}
        style={[styles.button, { backgroundColor: colors.primary }]}
      >
        <Text variant="bodyStrong" tone="onPrimary">
          {t('common.next')}
        </Text>
      </Pressable>
    </Screen>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: 48,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: space.xl,
  },
});
