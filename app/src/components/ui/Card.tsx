import type { PropsWithChildren } from 'react';
import { StyleSheet, View, type StyleProp, type ViewProps, type ViewStyle } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space, type ColorTokens } from '@/theme/tokens';

export interface CardProps extends PropsWithChildren, Pick<ViewProps, 'accessibilityLabel' | 'role'> {
  /** 'block' is the large primary block on the Today screen. */
  size?: 'card' | 'block';
  tone?: Extract<keyof ColorTokens, 'surface' | 'surface2' | 'powerOnSoft' | 'powerOffSoft' | 'dangerSoft' | 'warningSoft'>;
  style?: StyleProp<ViewStyle>;
  /** Full-frame semantic border (flat architectural framing, no left-side accent stripe; T-158). */
  highlight?: Extract<keyof ColorTokens, 'warning' | 'danger' | 'success' | 'powerOn' | 'powerOff'>;
  /** Thicker 2 px frame for the main hero block. */
  emphasized?: boolean;
}

export function Card({ children, size = 'card', tone = 'surface', style, highlight, emphasized = false, ...rest }: CardProps) {
  const { colors } = useTheme();
  const borderColor = highlight
    ? colors[highlight]
    : tone === 'dangerSoft'
      ? colors.danger
      : tone === 'warningSoft'
        ? colors.warning
        : colors.border;

  return (
    <View
      {...rest}
      style={[
        styles.base,
        {
          backgroundColor: colors[tone],
          borderRadius: size === 'block' ? radius.block : radius.card,
          borderColor,
          borderWidth: emphasized ? 2 : 1,
          padding: size === 'block' ? space.xl : space.md,
        },
        style,
      ]}
    >
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  base: { gap: space.sm },
});
