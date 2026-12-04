// Design tokens. Source: prompts/02_ДИЗАЙН.md, mirrored in design/tokens.json.
// Components must take colors only from here.

export type ColorTokens = {
  bg: string;
  surface: string;
  surface2: string;
  border: string;
  text: string;
  text2: string;
  text3: string;
  powerOn: string;
  powerOnSoft: string;
  powerOff: string;
  powerOffSoft: string;
  maybe: string;
  primary: string;
  onPrimary: string;
  success: string;
  warning: string;
  danger: string;
  dangerSoft: string;
  warningSoft: string;
};

export const lightColors: ColorTokens = {
  bg: '#F6F4EF',
  surface: '#FFFFFF',
  surface2: '#EFECE4',
  border: '#DDD8CC',
  text: '#1D1F1E',
  text2: '#5B605C',
  text3: '#8A8E88',
  powerOn: '#D9961A',
  powerOnSoft: '#F6E7C6',
  powerOff: '#3E4A57',
  powerOffSoft: '#DDE2E7',
  maybe: '#B9B2A3',
  primary: '#1F3A33',
  onPrimary: '#FFFFFF',
  success: '#2F7D5B',
  warning: '#B7791F',
  danger: '#B23A2E',
  dangerSoft: '#F4DEDA',
  warningSoft: '#F5E6CC',
};

export const darkColors: ColorTokens = {
  bg: '#111312',
  surface: '#1A1D1C',
  surface2: '#232725',
  border: '#2E3330',
  text: '#ECEAE4',
  text2: '#A3A79F',
  text3: '#737870',
  powerOn: '#E2A73A',
  powerOnSoft: '#3A2F1A',
  powerOff: '#8796A6',
  powerOffSoft: '#222A33',
  maybe: '#6E695F',
  primary: '#CFE3DA',
  onPrimary: '#10201B',
  success: '#5DB58C',
  warning: '#D9A54A',
  danger: '#E0705F',
  dangerSoft: '#3A211D',
  warningSoft: '#362B18',
};

export const space = {
  xxs: 4,
  xs: 8,
  sm: 12,
  md: 16,
  lg: 20,
  xl: 24,
  xxl: 32,
  xxxl: 40,
  huge: 56,
} as const;

/**
 * Corners: at most 3 px everywhere (Denis, 02_ДИЗАЙН.md section 4, T-085).
 * sm - small elements: chips, fields, indicators, bars, checkboxes.
 * card, block - cards, buttons, banners and toasts, modals, large blocks.
 * round - only for what is round by meaning: charge lights, the slider knob. Nothing else.
 */
export const radius = {
  sm: 2,
  card: 3,
  block: 3,
  round: 999,
} as const;

/** Largest corner allowed outside `radius.round` (checked by src/theme/__tests__/radius.test.ts). */
export const MAX_RADIUS = 3;

export const fonts = {
  regular: 'Onest-Regular',
  medium: 'Onest-Medium',
  semibold: 'Onest-SemiBold',
  bold: 'Onest-Bold',
} as const;

export type TypeVariant =
  | 'display'
  | 'h1'
  | 'h2'
  | 'h3'
  | 'body'
  | 'bodyStrong'
  | 'caption'
  | 'micro';

export const typeScale: Record<TypeVariant, { fontSize: number; lineHeight: number; fontFamily: string }> = {
  display: { fontSize: 56, lineHeight: 60, fontFamily: fonts.bold },
  h1: { fontSize: 28, lineHeight: 34, fontFamily: fonts.semibold },
  h2: { fontSize: 22, lineHeight: 28, fontFamily: fonts.semibold },
  h3: { fontSize: 18, lineHeight: 24, fontFamily: fonts.semibold },
  body: { fontSize: 16, lineHeight: 24, fontFamily: fonts.regular },
  bodyStrong: { fontSize: 16, lineHeight: 24, fontFamily: fonts.medium },
  caption: { fontSize: 13, lineHeight: 18, fontFamily: fonts.medium },
  micro: { fontSize: 11, lineHeight: 14, fontFamily: fonts.medium },
};

export const motion = {
  fast: 150,
  base: 200,
  slow: 250,
} as const;

export const layout = {
  screenPaddingPhone: 16,
  screenPaddingTablet: 24,
  maxContentWidth: 720,
  maxWideContentWidth: 1080,
  minTouchTarget: 48,
  tabletBreakpoint: 768,
} as const;
