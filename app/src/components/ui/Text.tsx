import { Text as RNText, type TextProps as RNTextProps, type TextStyle } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { typeScale, type ColorTokens, type TypeVariant } from '@/theme/tokens';

export type TextTone = Extract<
  keyof ColorTokens,
  'text' | 'text2' | 'text3' | 'onPrimary' | 'primary' | 'success' | 'warning' | 'danger'
>;

export interface TextProps extends RNTextProps {
  variant?: TypeVariant;
  tone?: TextTone;
  tabular?: boolean;
  align?: TextStyle['textAlign'];
}

export function Text({ variant = 'body', tone = 'text', tabular, align, style, ...rest }: TextProps) {
  const { colors } = useTheme();
  const base = typeScale[variant];
  return (
    <RNText
      maxFontSizeMultiplier={variant === 'display' ? 1.3 : 2}
      style={[
        base,
        { color: colors[tone] },
        tabular || variant === 'display' ? { fontVariant: ['tabular-nums'] } : null,
        align ? { textAlign: align } : null,
        style,
      ]}
      {...rest}
    />
  );
}
