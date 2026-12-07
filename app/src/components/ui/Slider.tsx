import { useEffect, useRef, useState } from 'react';
import { PanResponder, Platform, StyleSheet, View, type LayoutChangeEvent } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius } from '@/theme/tokens';

export interface SliderProps {
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
  accessibilityLabel: string;
  /** Spoken value, for example "75 %". */
  valueText: string;
}

const THUMB_W = 24;
const THUMB_H = 30;

/** Stepped horizontal slider: drag, tap on the track, arrow keys on the web, swipe actions for screen readers. */
export function Slider({ value, onChange, min = 0, max = 1, step = 0.05, accessibilityLabel, valueText }: SliderProps) {
  const { colors } = useTheme();
  const [width, setWidth] = useState(0);
  const widthRef = useRef(0);
  const startX = useRef(0);
  const onChangeRef = useRef(onChange);

  const clampStep = (v: number) => {
    const stepped = Math.round((v - min) / step) * step + min;
    return Math.min(max, Math.max(min, Math.round(stepped * 1000) / 1000));
  };
  const fromX = (x: number) => {
    const w = Math.max(1, widthRef.current - THUMB_W);
    return clampStep(min + ((x - THUMB_W / 2) / w) * (max - min));
  };

  // Handlers read the latest props through refs, updated after each render (refs are not touched while rendering).
  const fromXRef = useRef(fromX);
  useEffect(() => {
    onChangeRef.current = onChange;
    fromXRef.current = fromX;
  });

  // Created once. PanResponder calls these handlers only on touch events, never while rendering, so the refs
  // they read are not render-time reads; the lint rule cannot see that through PanResponder.create.
  // eslint-disable-next-line react-hooks/refs
  const [pan] = useState(() =>
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: (e) => {
        startX.current = e.nativeEvent.locationX;
        onChangeRef.current(fromXRef.current(startX.current));
      },
      onPanResponderMove: (_e, g) => onChangeRef.current(fromXRef.current(startX.current + g.dx)),
    }),
  );

  const onLayout = (e: LayoutChangeEvent) => {
    widthRef.current = e.nativeEvent.layout.width;
    setWidth(e.nativeEvent.layout.width);
  };

  const frac = (value - min) / (max - min);
  const thumbLeft = Math.max(0, (width - THUMB_W) * frac);

  const webKeys =
    Platform.OS === 'web'
      ? {
          tabIndex: 0,
          onKeyDown: (e: { key: string; preventDefault: () => void }) => {
            if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
              e.preventDefault();
              onChange(clampStep(value + step));
            } else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
              e.preventDefault();
              onChange(clampStep(value - step));
            } else if (e.key === 'Home') {
              onChange(min);
            } else if (e.key === 'End') {
              onChange(max);
            }
          },
        }
      : {};

  return (
    <View
      onLayout={onLayout}
      role="slider"
      accessibilityLabel={accessibilityLabel}
      aria-valuemin={Math.round(min * 100)}
      aria-valuemax={Math.round(max * 100)}
      aria-valuenow={Math.round(value * 100)}
      aria-valuetext={valueText}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={(e) => {
        if (e.nativeEvent.actionName === 'increment') onChange(clampStep(value + step));
        if (e.nativeEvent.actionName === 'decrement') onChange(clampStep(value - step));
      }}
      style={styles.root}
      {...(webKeys as object)}
      {...pan.panHandlers}
    >
      <View pointerEvents="none" style={[styles.track, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
        <View style={[styles.fill, { width: thumbLeft + THUMB_W / 2, backgroundColor: colors.primary }]} />
      </View>
      <View
        pointerEvents="none"
        style={[styles.thumb, { left: thumbLeft, backgroundColor: colors.surface, borderColor: colors.primary }]}
      >
        <View style={[styles.notch, { backgroundColor: colors.primary }]} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { height: layout.minTouchTarget, justifyContent: 'center' },
  track: { height: 8, borderRadius: radius.sm, borderWidth: 1, overflow: 'hidden' },
  fill: { height: '100%' },
  thumb: {
    position: 'absolute',
    top: (layout.minTouchTarget - THUMB_H) / 2,
    width: THUMB_W,
    height: THUMB_H,
    borderRadius: radius.sm,
    borderWidth: 2,
    alignItems: 'center',
    justifyContent: 'center',
  },
  notch: { width: 2, height: 14 },
});
