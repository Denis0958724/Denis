import { Animated, Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { Text } from './Text';
import { COMPACT_HEIGHT, hitBandStyle } from './touchArea';
import { usePressFeedback } from './usePressFeedback';

export interface Segment<T extends string> {
  value: T;
  label: string;
  disabled?: boolean;
}

export interface SegmentedControlProps<T extends string> {
  segments: Segment<T>[];
  value: T;
  onChange: (value: T) => void;
  accessibilityLabel: string;
}

function SegmentItem({
  label,
  selected,
  disabled,
  onPress,
}: {
  label: string;
  selected: boolean;
  disabled?: boolean;
  onPress: () => void;
}) {
  const { colors } = useTheme();
  const feedback = usePressFeedback(Boolean(disabled));

  return (
    <Pressable
      role="tab"
      aria-selected={selected}
      aria-disabled={disabled}
      disabled={disabled}
      onPress={onPress}
      onPressIn={feedback.onPressIn}
      onPressOut={feedback.onPressOut}
      onFocus={feedback.onFocus}
      onBlur={feedback.onBlur}
      style={[hitBandStyle, styles.hit]}
    >
      <Animated.View
        style={[
          styles.segment,
          selected ? { backgroundColor: colors.primary, borderColor: colors.primary } : null,
          feedback.focused ? { borderColor: colors.text } : null,
          disabled ? styles.disabled : null,
          { transform: [{ scale: feedback.scale }] },
        ]}
      >
        <Text variant={selected ? 'bodyStrong' : 'body'} tone={selected ? 'onPrimary' : 'text2'} numberOfLines={1}>
          {label}
        </Text>
      </Animated.View>
    </Pressable>
  );
}

export function SegmentedControl<T extends string>({
  segments,
  value,
  onChange,
  accessibilityLabel,
}: SegmentedControlProps<T>) {
  const { colors } = useTheme();
  return (
    <View
      role="tablist"
      accessibilityLabel={accessibilityLabel}
      style={[styles.track, { backgroundColor: colors.surface2, borderColor: colors.border }]}
    >
      {segments.map((s) => (
        <SegmentItem
          key={s.value}
          label={s.label}
          selected={s.value === value}
          disabled={s.disabled}
          onPress={() => onChange(s.value)}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  track: {
    flexDirection: 'row',
    borderRadius: radius.sm,
    borderWidth: 1,
    padding: space.xxs,
    gap: space.xxs,
  },
  // The band covers the track padding above and below, so the whole 48 px is pressable.
  hit: { flex: 1, borderRadius: radius.sm },
  segment: {
    minHeight: COMPACT_HEIGHT,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: space.xs,
  },
  disabled: { opacity: 0.5 },
});
