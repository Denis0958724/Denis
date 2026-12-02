import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { Icon } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';

import { Button } from './Button';
import { Text } from './Text';

export type BannerTone = 'neutral' | 'warning' | 'danger';

export interface BannerProps {
  tone?: BannerTone;
  title: string;
  body?: string;
  actionLabel?: string;
  onAction?: () => void;
  /** Emergency outage gets the single alert sign allowed by the guide. */
  showAlertIcon?: boolean;
  children?: ReactNode;
}

export function Banner({ tone = 'neutral', title, body, actionLabel, onAction, showAlertIcon, children }: BannerProps) {
  const { colors } = useTheme();
  const bg = tone === 'danger' ? colors.dangerSoft : tone === 'warning' ? colors.warningSoft : colors.surface2;
  return (
    <View
      role={tone === 'neutral' ? 'status' : 'alert'}
      aria-live={tone === 'neutral' ? 'polite' : 'assertive'}
      style={[styles.root, { backgroundColor: bg }]}
    >
      <View style={styles.row}>
        {showAlertIcon ? <Icon name="alert" size={24} color={colors.danger} /> : null}
        <View style={styles.texts}>
          <Text variant="bodyStrong">{title}</Text>
          {body ? <Text variant="caption" tone="text2">{body}</Text> : null}
        </View>
      </View>
      {children}
      {actionLabel && onAction ? (
        <Button label={actionLabel} onPress={onAction} variant="secondary" style={styles.action} />
      ) : null}
    </View>
  );
}

/** Thin strip at the top when there is no connection. */
export function OfflineBanner({ text }: { text: string }) {
  const { colors } = useTheme();
  return (
    <View role="status" style={[styles.offline, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
      <Text variant="caption" tone="text2" align="center">
        {text}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { borderRadius: radius.card, padding: space.md, gap: space.sm },
  row: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' },
  texts: { flex: 1, gap: space.xxs },
  action: { alignSelf: 'flex-start' },
  offline: {
    paddingVertical: space.xs,
    paddingHorizontal: space.md,
    borderWidth: 1,
    borderRadius: radius.sm,
  },
});
