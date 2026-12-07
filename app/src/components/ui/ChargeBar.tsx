import { StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';

export interface ChargeBarProps {
  /** 0..1 */
  level: number;
  /** Optional uncertainty range, for example a blinking LED segment: 0.5..0.75. */
  range?: { min: number; max: number };
  height?: number;
  accessibilityLabel: string;
}

const SEGMENTS = 10;

export function chargeTone(level: number): 'success' | 'warning' | 'danger' | 'text2' {
  if (level < 0.1) return 'danger';
  if (level < 0.25) return 'warning';
  if (level >= 0.95) return 'success';
  return 'text2';
}

/** 10-cell architectural segmented charge bar (sharp 0 px cells, hardware LCD meter feel). */
export function ChargeBar({ level, range, height = 10, accessibilityLabel }: ChargeBarProps) {
  const { colors } = useTheme();
  const clamped = Math.min(1, Math.max(0, level));
  const fill = colors[chargeTone(clamped)];
  const solidLevel = range ? Math.min(1, Math.max(0, range.min)) : clamped;
  const solidCount = Math.round(solidLevel * SEGMENTS);
  const maxCount = range ? Math.round(Math.min(1, Math.max(range.min, range.max)) * SEGMENTS) : solidCount;

  return (
    <View
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped * 100)}
      accessibilityLabel={accessibilityLabel}
      style={[styles.row, { height }]}
    >
      {Array.from({ length: SEGMENTS }, (_, idx) => {
        const isSolid = idx < solidCount;
        const isRange = !isSolid && idx < maxCount;
        return (
          <View
            key={idx}
            style={[
              styles.cell,
              {
                backgroundColor: isSolid ? fill : isRange ? colors.maybe : colors.surface2,
                borderColor: isSolid ? fill : colors.border,
              },
            ]}
          />
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    gap: 2,
    alignItems: 'stretch',
  },
  cell: {
    flex: 1,
    borderWidth: 1,
  },
});
