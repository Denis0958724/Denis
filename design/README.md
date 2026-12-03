# design/

Source of truth for the visual system is `prompts/02_ДИЗАЙН.md`. This folder holds what is derived from it.

| Path | What |
|---|---|
| `tokens.json` | Colors (light, dark), spacing, radii, type scale, motion, layout. Mirrored in `app/src/theme/tokens.ts`; a jest test checks they match. |
| `icons/*.svg` | Icon sources: grid 24, live area 20, stroke 1.75, round caps and joins, no fills. |
| `icons/sheet.html` | Preview of every icon at 16, 20, 24, 32 px in both themes. Generated. |
| `scripts/build-icons.mjs` | Generates `app/src/icons/glyphs.ts` and `icons/sheet.html` from `icons/*.svg`. Run `node design/scripts/build-icons.mjs` from the project root after editing an SVG. |
| `scripts/contrast.mjs` | WCAG contrast report for all token pairs: `node design/scripts/contrast.mjs`. |
| `screens/` | Screenshots for UI review (light and dark, 360 and 1280 px). |

## Tokens added beyond the guide

The guide mentions a `danger-soft` background (section 6.5) without defining it. Added, with AA contrast checked:

| Token | Light | Dark | Use |
|---|---|---|---|
| `dangerSoft` | `#F4DEDA` | `#3A211D` | emergency outage banner background |
| `warningSoft` | `#F5E6CC` | `#362B18` | schedule-changed and soon-outage banners |

Text on both is `text` (12.9:1 light, 12.3:1 dark for `dangerSoft`).

## Known contrast exception

In the light theme `powerOn` (#D9961A) against `bg` and `surface` is 2.3-2.5:1, below the 3:1 non-text guideline. We keep the guide's color because:
- on the day strip a `powerOn` segment always sits next to `powerOff` segments (8.2:1 against the background) inside a track with a 1 px `border`;
- the state is never shown by color alone: every strip has a text label and an accessibility label, the schedule list repeats the windows in words, and `maybe` is hatched.

In the dark theme `powerOn` (#E2A73A) and `powerOff` (#8796A6), both from the guide, differ mostly in hue: 1.41:1 in
lightness (the jest test only asks for 1.4). Amber against blue-grey stays apart for the common red-green colour
blindness, but in greyscale the two segments look alike. The same mitigation applies (labels, the list in words,
hatching for `maybe`). If the guide is revised, a darker `powerOff` (about #5E6B78) would give about 2.5:1 to `powerOn`
while staying above 3:1 against `bg` (3.4:1) and `surface` (3.1:1). Noted in the T-004 review, 2026-12-03.

## text3 is for inactive things only

`text3` on `bg` is 3.0:1, enough only for large or non-essential text. The line "Джерело ... · оновлено 14:05" is small and important (honesty principle), so it uses `text2` (5.8:1), not `text3` as the guide's 6.1 suggests. `text3` stays for disabled controls and placeholders.

## Components

Base components live in `app/src/components/ui/`: `Text`, `Button` (primary, secondary, text), `Card` (card and block sizes, soft tones, left accent), `SegmentedControl`, `DayStrip` (24 h strip: on, off, hatched maybe, now line, 00-24 labels), `ChargeBar` (horizontal, optional range), `Banner` and `OfflineBanner`, `ListRow`, `Skeleton` (static, no shimmer), `Screen` (safe area, centered column up to 720 px, 1080 for wide screens). A live gallery is at `/dev-ui` in development builds.

## Theme selection

Modes: `auto` (default), `light`, `dark`. `auto` is dark when the system asks for dark and also between 21:00 and 07:00, even if the system is light: at night during an outage the OLED screen should spend as little battery as possible.
