// Smooth theme change on the web (02_ДИЗАЙН.md 6.4б): for the length of the switch every element's
// colours transition, so the whole app flows from the old theme to the new one instead of jumping.
// The style is removed right after, so it never slows normal interaction. Native apps switch under the
// saving window (SavingOverlay crossfades its own colours).
import { Platform } from 'react-native';

const STYLE_ID = 'svitlo-theme-crossfade';

export function crossfadeCss(ms: number): string {
  const props = ['background-color', 'color', 'border-color', 'fill', 'stroke'];
  const transition = props.map((p) => `${p} ${ms}ms ease-in-out`).join(', ');
  return `*, *::before, *::after { transition: ${transition} !important; }`;
}

/** Starts the colour transition; returns a cleanup. A no-op off the web or with ms <= 0 (reduced motion). */
export function startThemeCrossfade(ms: number): () => void {
  if (Platform.OS !== 'web' || typeof document === 'undefined' || ms <= 0) return () => undefined;
  const remove = () => document.getElementById(STYLE_ID)?.remove();
  remove();
  const el = document.createElement('style');
  el.id = STYLE_ID;
  el.textContent = crossfadeCss(ms);
  document.head.appendChild(el);
  const timer = setTimeout(remove, ms + 80);
  return () => {
    clearTimeout(timer);
    remove();
  };
}
