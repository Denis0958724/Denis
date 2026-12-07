import { useId, useMemo, useState } from 'react';
import { Pressable, StyleSheet, View, type LayoutChangeEvent } from 'react-native';
import { useTranslation } from 'react-i18next';
import Svg, { ClipPath, Defs, G, Line, Pattern, Rect } from 'react-native-svg';

import type { ScheduleSlot } from '@/domain/types';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

import { describeSpans, toSpans } from './slots';
import { Text } from './Text';

export interface DayStripProps {
  slots: ScheduleSlot[];
  /** Minutes since local midnight for the "now" line; omit for other days. */
  nowMinutes?: number | null;
  height?: number;
  showLabels?: boolean;
  onPress?: () => void;
  /** Overrides the generated screen reader text (for example when there is no schedule). */
  accessibilityLabel?: string;
  accessibilityHint?: string;
}

const HOURS = [0, 6, 12, 18, 24];
const INNER_TICKS = [6, 12, 18];

export function DayStrip({
  slots,
  nowMinutes,
  height = 32,
  showLabels = true,
  onPress,
  accessibilityLabel,
  accessibilityHint,
}: DayStripProps) {
  const { colors } = useTheme();
  const { t } = useTranslation();
  const [width, setWidth] = useState(0);
  const rawId = useId();
  const id = rawId.replace(/[^a-zA-Z0-9]/g, '');
  const spans = useMemo(() => toSpans(slots), [slots]);
  const label = accessibilityLabel ?? describeSpans(spans, (k, p) => t(k, p ?? {}));

  const onLayout = (e: LayoutChangeEvent) => setWidth(Math.round(e.nativeEvent.layout.width));
  const x = (minute: number) => (minute / 1440) * width;
  const marker = 4;

  const strip = (
    <View>
      <View onLayout={onLayout} style={{ height: height + marker * 2 }}>
        {width > 0 ? (
          <Svg width={width} height={height + marker * 2} pointerEvents="none" aria-hidden>
            <Defs>
              <ClipPath id={`clip${id}`}>
                <Rect x={0.5} y={marker + 0.5} width={width - 1} height={height - 1} rx={0} ry={0} />
              </ClipPath>
              <Pattern id={`hatch${id}`} patternUnits="userSpaceOnUse" width={6} height={6} patternTransform="rotate(45)">
                <Line x1={0} y1={0} x2={0} y2={6} stroke={colors.maybe} strokeWidth={2.5} />
              </Pattern>
            </Defs>
            <G clipPath={`url(#clip${id})`}>
              <Rect x={0} y={marker} width={width} height={height} fill={colors.surface2} />
              {spans.map((s) =>
                s.state === 'maybe' ? (
                  <Rect
                    key={`${s.start}-${s.end}`}
                    x={x(s.start)}
                    y={marker}
                    width={x(s.end) - x(s.start)}
                    height={height}
                    fill={`url(#hatch${id})`}
                  />
                ) : (
                  <Rect
                    key={`${s.start}-${s.end}`}
                    x={x(s.start)}
                    y={marker}
                    width={x(s.end) - x(s.start)}
                    height={height}
                    fill={s.state === 'on' ? colors.powerOn : colors.powerOff}
                  />
                ),
              )}
              {INNER_TICKS.map((h) => {
                const tx = Math.round(x(h * 60)) + 0.5;
                return (
                  <Line
                    key={h}
                    x1={tx}
                    y1={marker}
                    x2={tx}
                    y2={marker + height}
                    stroke={colors.bg}
                    strokeOpacity={0.35}
                    strokeWidth={1}
                  />
                );
              })}
            </G>
            <Rect
              x={0.5}
              y={marker + 0.5}
              width={width - 1}
              height={height - 1}
              rx={0}
              ry={0}
              fill="none"
              stroke={colors.border}
              strokeWidth={1}
            />
            {nowMinutes != null && nowMinutes >= 0 && nowMinutes <= 1440 ? (
              <Rect
                x={Math.min(width - 2, Math.max(0, x(nowMinutes) - 1))}
                y={0}
                width={2}
                height={height + marker * 2}
                rx={0}
                fill={colors.text}
              />
            ) : null}
          </Svg>
        ) : null}
      </View>
      {showLabels ? (
        <View style={styles.labels} aria-hidden>
          {HOURS.map((h) => (
            <Text
              key={h}
              variant="micro"
              tone="text2"
              tabular
              style={[
                styles.label,
                h === 0 ? styles.labelStart : h === 24 ? styles.labelEnd : { left: `${(h / 24) * 100}%` },
              ]}
            >
              {String(h).padStart(2, '0')}
            </Text>
          ))}
        </View>
      ) : null}
    </View>
  );

  if (!onPress) {
    return (
      <View role="img" accessibilityLabel={label}>
        {strip}
      </View>
    );
  }
  return (
    <Pressable
      onPress={onPress}
      role="button"
      accessibilityLabel={label}
      accessibilityHint={accessibilityHint}
      style={({ focused }: { pressed: boolean; focused?: boolean }) => [
        styles.pressable,
        focused ? { borderColor: colors.text } : null,
      ]}
    >
      {strip}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressable: { borderWidth: 1, borderColor: 'transparent', minHeight: 48 },
  labels: { height: 16, marginTop: space.xxs },
  label: { position: 'absolute', top: 0, width: 24, marginLeft: -12, textAlign: 'center' },
  labelStart: { left: 0, marginLeft: 0, textAlign: 'left' },
  labelEnd: { right: 0, marginLeft: 0, textAlign: 'right' },
});
