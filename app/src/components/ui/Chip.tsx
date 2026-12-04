import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { Text } from './Text';
import { COMPACT_HEIGHT, hitBandStyle } from './touchArea';

export interface ChipProps {
  label: string;
  selected?: boolean;
  onPress: () => void;
  /** Device-type silhouettes only (02_ДИЗАЙН.md section 5, item 4). */
  icon?: ReactNode;
  accessibilityLabel?: string;
  /** 'radio' inside a single-choice group, 'checkbox' for an on/off option, 'button' for suggestions. */
  role?: 'radio' | 'checkbox' | 'button';
}

export function Chip({ label, selected = false, onPress, icon, accessibilityLabel, role = 'radio' }: ChipProps) {
  const { colors } = useTheme();
  return (
    <Pressable
      onPress={onPress}
      role={role}
      aria-checked={role === 'button' ? undefined : selected}
      accessibilityLabel={accessibilityLabel ?? label}
      style={[hitBandStyle, styles.hit]}
    >
      {({ focused }: { pressed: boolean; focused?: boolean }) => (
        <View
          style={[
            styles.chip,
            {
              backgroundColor: selected ? colors.primary : colors.surface,
              borderColor: focused ? colors.text : selected ? colors.primary : colors.border,
            },
          ]}
        >
          <View style={styles.row}>
            {icon}
            <Text variant="bodyStrong" tone={selected ? 'onPrimary' : 'text'} numberOfLines={1}>
              {label}
            </Text>
          </View>
        </View>
      )}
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
  hit: { borderRadius: radius.sm },
  chip: {
    minHeight: COMPACT_HEIGHT,
    paddingHorizontal: space.md,
    borderRadius: radius.sm,
    borderWidth: 1,
    justifyContent: 'center',
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  group: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
});
