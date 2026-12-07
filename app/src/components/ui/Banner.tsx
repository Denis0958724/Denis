import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import Svg, { Path } from 'react-native-svg';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import { Button } from './Button';
import { FadeIn } from './FadeIn';
import { Text } from './Text';

export type BannerTone = 'neutral' | 'warning' | 'danger';

export interface BannerProps {
  tone?: BannerTone;
  title: string;
  body?: string;
  actionLabel?: string;
  onAction?: () => void;
  /** Shows the thin close cross at the top right. */
  onDismiss?: () => void;
  children?: ReactNode;
}

/**
 * Flat architectural notice banner (T-158): surface fill, crisp 1 px border, 0 px corners,
 * bold title, tabular body, thin close cross on the right, zero drop shadow.
 */
export function Banner({ tone = 'neutral', title, body, actionLabel, onAction, onDismiss, children }: BannerProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const frame =
    tone === 'danger' ? colors.danger : tone === 'warning' ? colors.warning : colors.border;
  return (
    <FadeIn>
      <View
        role={tone === 'neutral' ? 'status' : 'alert'}
        aria-live={tone === 'neutral' ? 'polite' : 'assertive'}
        style={[styles.root, { backgroundColor: colors.surface, borderColor: frame }]}
      >
        <View style={styles.row}>
          <View style={styles.texts}>
            <Text variant="bodyStrong">{title}</Text>
            {body ? (
              <Text variant="caption" tone="text2" tabular>
                {body}
              </Text>
            ) : null}
          </View>
          {onDismiss ? (
            <Pressable
              role="button"
              accessibilityLabel={t('common.close')}
              onPress={onDismiss}
              style={styles.close}
            >
              <Svg width={14} height={14} viewBox="0 0 14 14" aria-hidden>
                <Path d="M2 2l10 10M12 2L2 12" stroke={colors.text3} strokeWidth={1.25} strokeLinecap="round" />
              </Svg>
            </Pressable>
          ) : null}
        </View>
        {children}
        {actionLabel && onAction ? (
          <Button label={actionLabel} onPress={onAction} variant="secondary" style={styles.action} />
        ) : null}
      </View>
    </FadeIn>
  );
}

/** Thin strip at the top when there is no connection. */
export function OfflineBanner({ text }: { text: string }) {
  const { colors } = useTheme();
  return (
    <FadeIn>
      <View role="status" style={[styles.offline, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
        <Text variant="caption" tone="text2" align="center">
          {text}
        </Text>
      </View>
    </FadeIn>
  );
}

const styles = StyleSheet.create({
  root: {
    borderRadius: radius.card,
    borderWidth: 1,
    padding: space.md,
    gap: space.sm,
  },
  row: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' },
  texts: { flex: 1, gap: space.xxs },
  // A real 48 px target (hitSlop does not work on the web, T-078), pulled into the corner so the
  // thin cross sits where the reference has it.
  close: {
    width: layout.minTouchTarget,
    height: layout.minTouchTarget,
    marginTop: -space.sm,
    marginRight: -space.sm,
    marginBottom: -space.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  action: { alignSelf: 'flex-start' },
  offline: {
    paddingVertical: space.xs,
    paddingHorizontal: space.md,
    borderWidth: 1,
    borderRadius: radius.card,
  },
});
