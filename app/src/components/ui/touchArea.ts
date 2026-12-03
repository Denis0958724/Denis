import { layout, space } from '@/theme/tokens';

/** Visible height of compact controls (chips, segments): smaller than the touch target by design. */
export const COMPACT_HEIGHT = layout.minTouchTarget - space.xs;

/**
 * Transparent band above and below a compact control, so the pressable area reaches
 * layout.minTouchTarget on every platform. hitSlop does this on native, but react-native-web
 * ignores it, so in the PWA chips and segments were pressable at 40 px only (T-078).
 * The negative margin of the same size keeps the layout exactly as it was.
 */
export const HIT_BAND = (layout.minTouchTarget - COMPACT_HEIGHT) / 2;

export const hitBandStyle = { paddingVertical: HIT_BAND, marginVertical: -HIT_BAND } as const;
