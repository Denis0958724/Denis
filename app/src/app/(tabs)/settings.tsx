import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/ui/Screen';
import { Text } from '@/components/ui/Text';
import { useSettings, type Language, type ThemeMode } from '@/features/settings/store';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

function Choice({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  const { colors } = useTheme();
  return (
    <Pressable
      onPress={onPress}
      role="radio"
      aria-checked={selected}
      style={[
        styles.choice,
        {
          borderColor: selected ? colors.primary : colors.border,
          backgroundColor: selected ? colors.surface2 : colors.surface,
        },
      ]}
    >
      <Text variant={selected ? 'bodyStrong' : 'body'}>{label}</Text>
    </Pressable>
  );
}

export default function SettingsScreen() {
  const { t } = useTranslation();
  const language = useSettings((s) => s.language);
  const themeMode = useSettings((s) => s.themeMode);
  const setLanguage = useSettings((s) => s.setLanguage);
  const setThemeMode = useSettings((s) => s.setThemeMode);

  const languages: { id: Language; label: string }[] = [
    { id: 'uk', label: t('settings.languageUk') },
    { id: 'en', label: t('settings.languageEn') },
  ];
  const themes: { id: ThemeMode; label: string }[] = [
    { id: 'auto', label: t('settings.themeAuto') },
    { id: 'light', label: t('settings.themeLight') },
    { id: 'dark', label: t('settings.themeDark') },
  ];

  return (
    <Screen>
      <Text variant="h1" accessibilityRole="header">
        {t('settings.title')}
      </Text>
      <View style={styles.group} accessibilityRole="radiogroup" accessibilityLabel={t('settings.language')}>
        <Text variant="h3">{t('settings.language')}</Text>
        {languages.map((l) => (
          <Choice key={l.id} label={l.label} selected={language === l.id} onPress={() => setLanguage(l.id)} />
        ))}
      </View>
      <View style={styles.group} accessibilityRole="radiogroup" accessibilityLabel={t('settings.theme')}>
        <Text variant="h3">{t('settings.theme')}</Text>
        {themes.map((m) => (
          <Choice key={m.id} label={m.label} selected={themeMode === m.id} onPress={() => setThemeMode(m.id)} />
        ))}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  group: { gap: space.xs },
  choice: {
    minHeight: 48,
    justifyContent: 'center',
    paddingHorizontal: space.md,
    borderWidth: 1,
    borderRadius: radius.sm,
  },
});
