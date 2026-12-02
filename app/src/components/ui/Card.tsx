import type { PropsWithChildren } from 'react';
import { StyleSheet, View, type StyleProp, type ViewProps, type ViewStyle } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space, type ColorTokens } from '@/theme/tokens';

export interface CardProps extends PropsWithChildren, Pick<ViewProps, 'accessibilityLabel' | 'role'> {
  /** 'block' is the large rounded block on the Today screen. */
  size?: 'card' | 'block';
  tone?: Extract<keyof ColorTokens, 'surface' | 'surface2' | 'powerOnSoft' | 'powerOffSoft' | 'dangerSoft' | 'warningSoft'>;
  style?: StyleProp<ViewStyle>;
  /** Soft 1 px accent on the left edge, for example a changed schedule. */
  accentLeft?: Extract<keyof ColorTokens, 'warning' | 'danger' | 'success'>;
}

export function Card({ children, size = 'card', tone = 'surface', style, accentLeft, ...rest }: CardProps) {
  const { colors, scheme } = useTheme();
  // Light theme: soft elevation on white cards. Dark theme: 1 px border instead of shadows.
  const plain = tone === 'surface';
  const borderColor = plain && scheme === 'dark' ? colors.border : 'transparent';
  return (
    <View
      {...rest}
      style={[
        styles.base,
        {
          backgroundColor: colors[tone],
          borderRadius: size === 'block' ? radius.block : radius.card,
          borderColor,
          padding: size === 'block' ? space.xl : space.md,
        },
        plain && scheme === 'light' ? [styles.elevated, { shadowColor: colors.text }] : null,
        accentLeft ? { borderLeftColor: colors[accentLeft] } : null,
        style,
      ]}
    >
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  base: { borderWidth: 1, gap: space.sm },
  elevated: {
    elevation: 1,
    shadowOpacity: 0.06,
    shadowRadius: 2,
    shadowOffset: { width: 0, height: 1 },
  },
});
