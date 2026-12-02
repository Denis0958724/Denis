import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, space } from '@/theme/tokens';

import { Text } from './Text';

export interface ListRowProps {
  label: string;
  value?: string;
  description?: string;
  onPress?: () => void;
  /** Only the notifications row in Settings has an icon (02_ДИЗАЙН.md section 5). */
  leading?: ReactNode;
  trailing?: ReactNode;
  last?: boolean;
  accessibilityHint?: string;
}

export function ListRow({ label, value, description, onPress, leading, trailing, last, accessibilityHint }: ListRowProps) {
  const { colors } = useTheme();
  const content = (
    <View style={styles.row}>
      {leading}
      <View style={styles.texts}>
        <Text>{label}</Text>
        {description ? (
          <Text variant="caption" tone="text2">
            {description}
          </Text>
        ) : null}
      </View>
      {value ? (
        <Text tone="text2" numberOfLines={1} style={styles.value}>
          {value}
        </Text>
      ) : null}
      {trailing}
    </View>
  );
  const border = last ? null : { borderBottomWidth: 1, borderBottomColor: colors.border };
  if (!onPress) return <View style={[styles.base, border]}>{content}</View>;
  return (
    <Pressable
      onPress={onPress}
      role="button"
      accessibilityLabel={value ? `${label}: ${value}` : label}
      accessibilityHint={accessibilityHint}
      style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
        styles.base,
        border,
        pressed ? { backgroundColor: colors.surface2 } : null,
        focused ? { backgroundColor: colors.surface2 } : null,
      ]}
    >
      {content}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { minHeight: layout.minTouchTarget + space.xs, justifyContent: 'center', paddingVertical: space.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  texts: { flex: 1, gap: space.xxs },
  value: { maxWidth: '50%' },
});
