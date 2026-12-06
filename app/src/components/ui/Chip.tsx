import type { ReactNode } from 'react';
import { Animated, Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { Text } from './Text';
import { COMPACT_HEIGHT, hitBandStyle } from './touchArea';
import { usePressFeedback } from './usePressFeedback';

export interface ChipProps {
  label: string;
  selected?: boolean;
  onPress: () => void;
  /** Device-type silhouettes only (02_ДИЗАЙН.md section 5, item 4). */
  icon?: ReactNode;
  accessibilityLabel?: string;
  /** 'radio' inside a single-choice group, 'checkbox' for an on/off option, 'button' for suggestions. */
  role?: 'radio' | 'checkbox' | 'button';
  /** Lines the label may take; long suggestion labels wrap instead of running past the edge (BUG-029). */
  lines?: number;
}

export function Chip({ label, selected = false, onPress, icon, accessibilityLabel, role = 'radio', lines = 1 }: ChipProps) {
  const { colors } = useTheme();
  const feedback = usePressFeedback();
  return (
    <Pressable
      onPress={onPress}
      onPressIn={feedback.onPressIn}
      onPressOut={feedback.onPressOut}
      onFocus={feedback.onFocus}
      onBlur={feedback.onBlur}
      role={role}
      aria-checked={role === 'button' ? undefined : selected}
      accessibilityLabel={accessibilityLabel ?? label}
      style={[hitBandStyle, styles.hit]}
    >
      <Animated.View
        style={[
          styles.chip,
          {
            backgroundColor: selected ? colors.primary : colors.surface,
            borderColor: feedback.focused ? colors.text : selected ? colors.primary : colors.border,
            transform: [{ scale: feedback.scale }],
          },
        ]}
      >
        <View style={styles.row}>
          {icon}
          <Text variant="bodyStrong" tone={selected ? 'onPrimary' : 'text'} numberOfLines={lines} style={styles.label}>
            {label}
          </Text>
        </View>
      </Animated.View>
    </Pressable>
  );
}

export function ChipGroup({ children, label }: { children: ReactNode; label: string }) {
  return (
    <View role="radiogroup" accessibilityLabel={label} style={styles.group}>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  // Same corners as the chip, so the browser focus outline around the pressable band follows the chip.
  // A chip is never wider than the row it sits in: a long label shrinks and ends with an ellipsis or wraps.
  hit: { borderRadius: radius.sm, maxWidth: '100%' },
  chip: {
    minHeight: COMPACT_HEIGHT,
    maxWidth: '100%',
    paddingHorizontal: space.md,
    borderRadius: radius.sm,
    borderWidth: 1,
    justifyContent: 'center',
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.xs, flexShrink: 1 },
  label: { flexShrink: 1 },
  group: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
});
