import type { PropsWithChildren } from 'react';
import { ScrollView, StyleSheet, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, space } from '@/theme/tokens';

export interface ScreenProps extends PropsWithChildren {
  scroll?: boolean;
  wide?: boolean;
  edges?: 'top' | 'none';
}

export function Screen({ children, scroll = true, wide = false, edges = 'top' }: ScreenProps) {
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const padding = width >= layout.tabletBreakpoint ? layout.screenPaddingTablet : layout.screenPaddingPhone;
  const maxWidth = wide ? layout.maxWideContentWidth : layout.maxContentWidth;

  const content = (
    <View style={[styles.column, { maxWidth, paddingHorizontal: padding }]}>{children}</View>
  );

  return (
    <View style={[styles.root, { backgroundColor: colors.bg, paddingTop: edges === 'top' ? insets.top : 0 }]}>
      {scroll ? (
        <ScrollView
          contentContainerStyle={[styles.scrollContent, { paddingBottom: space.xxl }]}
          keyboardShouldPersistTaps="handled"
        >
          {content}
        </ScrollView>
      ) : (
        content
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  scrollContent: { flexGrow: 1, alignItems: 'center' },
  column: { width: '100%', alignSelf: 'center', paddingTop: space.md, gap: space.md },
});
