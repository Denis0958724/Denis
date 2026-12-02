import { View, type DimensionValue } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius } from '@/theme/tokens';

export interface SkeletonProps {
  width?: DimensionValue;
  height: number;
  rounded?: keyof typeof radius;
}

/** Static placeholder in surface-2. No shimmer: loading should not burn battery. */
export function Skeleton({ width = '100%', height, rounded = 'sm' }: SkeletonProps) {
  const { colors } = useTheme();
  return (
    <View
      aria-hidden
      style={{ width, height, borderRadius: radius[rounded], backgroundColor: colors.surface2 }}
    />
  );
}
