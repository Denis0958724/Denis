import { useState } from 'react';
import { StyleSheet, TextInput, View, type KeyboardTypeOptions } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { fonts, layout, radius, space } from '@/theme/tokens';

import { Text } from './Text';

export interface TextFieldProps {
  label: string;
  value: string;
  onChangeText: (v: string) => void;
  placeholder?: string;
  hint?: string;
  error?: string | null;
  keyboardType?: KeyboardTypeOptions;
  suffix?: string;
  maxLength?: number;
}

export function TextField({ label, value, onChangeText, placeholder, hint, error, keyboardType, suffix, maxLength }: TextFieldProps) {
  const { colors } = useTheme();
  const [focused, setFocused] = useState(false);
  const numeric = keyboardType === 'numeric' || keyboardType === 'decimal-pad' || keyboardType === 'number-pad';
  return (
    <View style={styles.root}>
      <Text variant="caption" tone="text2">
        {label}
      </Text>
      <View
        style={[
          styles.box,
          {
            backgroundColor: focused ? colors.surface : colors.surface2,
            borderColor: error ? colors.danger : focused ? colors.primary : colors.border,
            borderWidth: focused || error ? 2 : 1,
            paddingHorizontal: focused || error ? space.sm - 1 : space.sm,
          },
        ]}
      >
        <TextInput
          value={value}
          onChangeText={onChangeText}
          placeholder={placeholder}
          placeholderTextColor={colors.text3}
          keyboardType={keyboardType}
          maxLength={maxLength}
          accessibilityLabel={label}
          accessibilityHint={hint}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          style={[
            styles.input,
            { color: colors.text, fontFamily: fonts.regular },
            numeric ? { fontVariant: ['tabular-nums'] } : null,
          ]}
        />
        {suffix ? (
          <Text tone="text2" style={styles.suffix}>
            {suffix}
          </Text>
        ) : null}
      </View>
      {error ? (
        <Text variant="caption" tone="danger" role="alert">
          {error}
        </Text>
      ) : hint ? (
        <Text variant="caption" tone="text2">
          {hint}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { gap: space.xxs },
  box: {
    minHeight: layout.minTouchTarget,
    borderRadius: radius.sm,
    borderWidth: 1,
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: space.sm,
  },
  input: { flex: 1, fontSize: 16, lineHeight: 22, paddingVertical: space.sm, minHeight: layout.minTouchTarget - 2 },
  suffix: { marginLeft: space.xs },
});
