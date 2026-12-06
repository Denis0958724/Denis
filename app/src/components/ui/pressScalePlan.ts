/** A restrained press target: two percent is enough to acknowledge a touch without making the UI jump. */
export const PRESSED_SCALE = 0.98;

/** Reduced motion keeps the control at its resting size; a normal press uses the subtle scale. */
export function pressScaleTarget(pressed: boolean, reducedMotion: boolean): number {
  return pressed && !reducedMotion ? PRESSED_SCALE : 1;
}
