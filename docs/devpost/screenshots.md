# Screenshots for the Devpost submission

Screenshots live in `design/screens/` and are captured from the real app (web build, headless
Chrome at 360 px and 1280 px) or from the deterministic demo mode `?demo=1`.
No mockups, no retouching, no synthetic screenshots.

## Required set (8 images)

| # | File | What it shows | Why it is on the page |
|---|---|---|---|
| 1 | `demo-changed-360-dark.png` | Today screen in dark theme, 360 px, demo step "schedule changed" | The main screen: status, countdown, 24-hour strip, and the block of actions to take now |
| 2 | `schedule-360-dark.png` | Schedule screen, 360 px, dark theme | The window list with the change marker (soft warning stripe, "changed at 13:40", old window struck through once) |
| 3 | `schedule-week-360-light.png` | Week segment of the schedule, 360 px, light theme | Today, tomorrow and week in one place, with source and last update time |
| 4 | `demo-emergency-1280-light.png` | Emergency outage state, desktop width, light theme | Calm banner instead of a red screen, and the plan switched to the economy mode |
| 5 | `T-019-devices-360-light.png` | Devices list, 360 px, light theme | Device card: type silhouette, charge bar with tabular percentage, "lasts until 23:40" |
| 6 | `T-018-recognized-360-dark.jpg` | Device added from a photo | "Recognised: power bank, 75 %" with a one-tap correction |
| 7 | `T-018b-sheet-leds-360-dark.png` | Charge sheet for a device with an LED indicator | The LED mode of the charge form, the mode that needs the photo model |
| 8 | `onboarding-360-light.png` | Region and queue selection, 360 px | How a person picks their region, queue and address |

## Optional extras

- `settings-notifications-360-dark.png` - notification lead time and the Web Push state.
- `settings-360-zoom130-dark.png` - the same screen at 130 % text scale, proof that nothing is
  clipped.
- `schedule-1280-light.png` - desktop layout of the schedule screen.
- `T-069-manual-editor-360-light.png` - offline 24-hour manual schedule editor for manual regions.
- `T-073-demo-bar-360-dark.png` and `T-073-demo-bar-1280-light.png` - non-overlapping top demo bar.

## How to re-capture

The app runs as a web build, so the shots are reproducible:

```powershell
cd app
$env:CI = '1'; npx.cmd expo start --web --port 8090
```

Use the demo mode for the states that are hard to reproduce by hand:

- `http://localhost:8090/?demo=1` - deterministic Kyiv data, queue `19.1`, fixed clock `10:00`.
- The demo panel (button "Demo" in the top right corner, or `Shift+D`) has four steps:
  `1. Schedule`, `2. Schedule changed`, `3. Emergency`, `4. Offline`.

Rules for every shot:

- Ukrainian by default, English for the wide-screen shots, so both languages are visible.
- Dark theme at 360 px, light theme at 1280 px: both themes have to be visible on the page.
- The source line and the time of the last update must be visible in the frame, because
  honesty about freshness is part of the product.
- No personal data, no real names, no addresses of a living person.
- No emoji in the interface and nothing that suggests the app is a chatbot.

## Video

The video is recorded separately, from the same demo mode, following
[docs/video/script.md](../video/script.md). Length target: 2 minutes 40 seconds to 2 minutes
55 seconds (the limit is 2-3 minutes).
