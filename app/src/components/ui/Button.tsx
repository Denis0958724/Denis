import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import { Text } from './Text';

export type ButtonVariant = 'primary' | 'secondary' | 'text';

export interface ButtonProps {
  label: string;
  onPress: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  busy?: boolean;
  /** Only for the allowed cases in 02_ДИЗАЙН.md section 5 (for example "Додати пристрій"). */
  icon?: ReactNode;
  accessibilityLabel?: string;
  accessibilityHint?: string;
  style?: StyleProp<ViewStyle>;
  stretch?: boolean;
}

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled,
  busy,
  icon,
  accessibilityLabel,
  accessibilityHint,
  style,
  stretch,
}: ButtonProps) {
  const { colors, scheme } = useTheme();
  const inactive = disabled || busy;

  const bg = variant === 'primary' ? colors.primary : variant === 'secondary' ? colors.surface : 'transparent';
  const fg = variant === 'primary' ? 'onPrimary' : 'text';
  const border = variant === 'secondary' ? colors.border : 'transparent';

  return (
    <Pressable
      onPress={onPress}
      disabled={inactive}
      role="button"
      aria-disabled={inactive}
      aria-busy={busy}
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityHint={accessibilityHint}
      style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
        styles.base,
        variant === 'text' ? styles.textVariant : null,
        stretch ? styles.stretch : null,
        {
          backgroundColor: bg,
          borderColor: focused ? colors.text : border,
          opacity: inactive ? 0.5 : pressed ? 0.85 : 1,
        },
        variant === 'secondary' && scheme === 'light' ? styles.lightElevation : null,
        style,
      ]}
    >
      <View style={styles.row}>
        {busy ? <ActivityIndicator size="small" color={variant === 'primary' ? colors.onPrimary : colors.text} /> : icon}
        <Text variant="bodyStrong" tone={fg} numberOfLines={2} align="center">
          {label}
        </Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: layout.minTouchTarget,
    paddingHorizontal: space.lg,
    paddingVertical: space.sm,
    borderRadius: radius.card,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  textVariant: { paddingHorizontal: space.sm },
  stretch: { alignSelf: 'stretch' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  lightElevation: { elevation: 1 },
});
