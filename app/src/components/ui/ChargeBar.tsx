import { View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius } from '@/theme/tokens';

export interface ChargeBarProps {
  /** 0..1 */
  level: number;
  /** Optional uncertainty range, for example a blinking LED segment: 0.5..0.75. */
  range?: { min: number; max: number };
  height?: number;
  accessibilityLabel: string;
}

export function chargeTone(level: number): 'success' | 'warning' | 'danger' | 'text2' {
  if (level < 0.1) return 'danger';
  if (level < 0.25) return 'warning';
  if (level >= 0.95) return 'success';
  return 'text2';
}

/** Horizontal charge indicator (not a ring), 02_ДИЗАЙН.md 6.3. */
export function ChargeBar({ level, range, height = 8, accessibilityLabel }: ChargeBarProps) {
  const { colors } = useTheme();
  const clamped = Math.min(1, Math.max(0, level));
  const fill = colors[chargeTone(clamped)];
  return (
    <View
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped * 100)}
      accessibilityLabel={accessibilityLabel}
      style={{ height, borderRadius: radius.pill, backgroundColor: colors.surface2, overflow: 'hidden' }}
    >
      {range ? (
        <View
          style={{
            position: 'absolute',
            left: `${range.min * 100}%`,
            width: `${Math.max(0, range.max - range.min) * 100}%`,
            top: 0,
            bottom: 0,
            backgroundColor: colors.maybe,
          }}
        />
      ) : null}
      <View style={{ width: `${(range ? range.min : clamped) * 100}%`, height: '100%', backgroundColor: fill, borderRadius: radius.pill }} />
    </View>
  );
}
