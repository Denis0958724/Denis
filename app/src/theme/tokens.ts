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
  bg: '#EDE7DC',
  surface: '#F7F3EA',
  surface2: '#E1D9C9',
  border: '#B8AE9B',
  text: '#141513',
  text2: '#424640',
  text3: '#686B63',
  powerOn: '#B86E00',
  powerOnSoft: '#E8D4A2',
  powerOff: '#253445',
  powerOffSoft: '#CBD4DE',
  maybe: '#999080',
  primary: '#162E27',
  onPrimary: '#F7F3EA',
  success: '#1D6A46',
  warning: '#9C5C00',
  danger: '#A1261B',
  dangerSoft: '#E8C5BF',
  warningSoft: '#E8D1A7',
};

export const darkColors: ColorTokens = {
  bg: '#121210',
  surface: '#1A1A17',
  surface2: '#25241F',
  border: '#3E3C34',
  text: '#F2EDE2',
  text2: '#B5AFA2',
  text3: '#868074',
  powerOn: '#E5A024',
  powerOnSoft: '#352811',
  powerOff: '#7D93AA',
  powerOffSoft: '#1E2731',
  maybe: '#736D61',
  primary: '#E5A024',
  onPrimary: '#14130F',
  success: '#4AA979',
  warning: '#E09A2B',
  danger: '#E06252',
  dangerSoft: '#381E1A',
  warningSoft: '#352812',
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
 * Corners: sharp 0 px architectural geometry everywhere (anti-slop redesign, T-158).
 * round - only for what is round by meaning: charge lights, the slider knob. Nothing else.
 */
export const radius = {
  sm: 0,
  card: 0,
  block: 0,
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
