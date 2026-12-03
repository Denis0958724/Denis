import { Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { Text } from './Text';
import { COMPACT_HEIGHT, hitBandStyle } from './touchArea';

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
      {segments.map((s) => {
        const selected = s.value === value;
        return (
          <Pressable
            key={s.value}
            role="tab"
            aria-selected={selected}
            aria-disabled={s.disabled}
            disabled={s.disabled}
            onPress={() => onChange(s.value)}
            style={[hitBandStyle, styles.hit]}
          >
            {({ focused }: { pressed: boolean; focused?: boolean }) => (
              <View
                style={[
                  styles.segment,
                  selected ? { backgroundColor: colors.surface, borderColor: colors.border } : null,
                  focused ? { borderColor: colors.text } : null,
                  s.disabled ? styles.disabled : null,
                ]}
              >
                <Text variant={selected ? 'bodyStrong' : 'body'} tone={selected ? 'text' : 'text2'} numberOfLines={1}>
                  {s.label}
                </Text>
              </View>
            )}
          </Pressable>
        );
      })}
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
