# Screenshots for the Devpost submission

Screenshots live in `design/screens/` and are captured from the real app (web build, headless
Chrome at 360 px and 1280 px) or from the deterministic demo mode `?demo=1`.
No mockups, no retouching, no synthetic screenshots.

The current set was re-captured on 2026-12-07 after the anti-slop redesign (T-158, T-159, T-161,
T-163): 0 px corners, flat 1-2 px frames instead of shadows, the new warm-paper/charcoal/ochre
palette, geometric icons, segmented charge meters, and no em-dashes. All eight required shots come
from the production web build of that day (`npm run build:web` with
`EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com`, `device_type.onnx` v3, sha `3da42858…`):
phone shots are 360x780 CSS px at DPR 2 (720x1560), the desktop shot is 1280x900 at DPR 1.
Shot #3 uses live Kyiv data from the live server; the others use the deterministic demo mode or the
dev-only photo state. The old files with the same names were replaced.

## Required set (8 images)

| # | File | What it shows | Why it is on the page |
|---|---|---|---|
| 1 | `demo-changed-360-dark.png` | Today screen in light theme, 360 px, demo step "schedule changed", scrolled to the status card | The push preview about the change, then status, countdown, 24-hour strip and the first action to take now |
| 2 | `schedule-360-dark.png` | Schedule screen, 360 px, dark theme, demo step "schedule changed" | The change marker ("changed at 09:50") with the previous outage windows struck through, above the day strip and the window list |
| 3 | `schedule-week-360-light.png` | Week segment of the schedule, 360 px, light theme, live Kyiv data (captured 07.12 19:05) | The week view with today published and tomorrow marked as expected, today's windows on the day strip, the schedule photo entry, and the source with the time of the last update |
| 4 | `demo-emergency-1280-light.png` | Emergency outage state, desktop width, light theme, in English | Calm banner instead of a red screen, and a plan that charges everything now because the outage has no known end |
| 5 | `T-019-devices-360-light.png` | Devices list, 360 px, light theme | Device cards: geometric type icon, 10-segment charge bar with tabular percentage, how long each device lasts without mains (the router through the power bank that feeds it), and how the forecast is computed. The line "forecast refined from your data" (Model 5) appears only after real readings and is not in this frame |
| 6 | `T-018-recognized-360-dark.jpg` | Recognition result after a series of 3 photos, 360x780 @ DPR 2 (720x1560), dark theme, demo mode (re-captured 07.12 on the current build with device_type v3) | "Розпізнано: павербанк, 50 %" and "За 3 кадрами", with the other candidate types offered in one tap; below the confidence threshold the same screen says "Схоже на: ..." instead |
| 7 | `T-018b-sheet-leds-360-dark.png` | Charge sheet for a device with an LED indicator, 360x780 @ DPR 2 (720x1560), dark theme (captured 07.12) | The LED mode of the charge form: 4 LEDs total, 3 lit, "Це приблизно 75 %", the mode that needs the photo model |
| 8 | `onboarding-360-light.png` | Onboarding step 2 of 3: choose a region, 360 px, light theme | How a person picks a region (Kyiv is marked as automatic); queue and address follow on the next step |

File names are historical and do not always match the theme in the frame: `demo-changed-360-dark.png`
is the light theme, `schedule-360-dark.png` and `T-018-recognized-360-dark.jpg` are dark, and the
optional `T-018c-server-result-360-light.png` is dark too.

## Optional extras

These optional shots were captured before the anti-slop redesign unless noted (most on 05.12); they
are not part of the required submission set. Re-capture before using them on the page.

- `settings-notifications-360-dark.png` - notification lead time and the Web Push state.
- `settings-360-zoom130-dark.png` - the same screen at 130 % text scale, proof that nothing is
  clipped.
- `schedule-1280-light.png` - desktop layout of the schedule screen.
- `T-069-manual-editor-360-light.png` - offline 24-hour manual schedule editor for manual regions (re-captured 2026-12-05, T-128: the full 24-hour grid where each tap cycles no power / maybe / power, hours 08-10 marked «Немає», and the Зберегти / Усе зі світлом / Скасувати actions).
- `T-018c-server-result-360-light.png` - the explicit "Recognize on the server" button with the
  note that the photo is sent only for recognition and is not stored.
- `T-073-demo-bar-360-dark.png` and `T-073-demo-bar-1280-light.png` - non-overlapping top demo bar.
- `T-089-preview-360-light.png` and `T-089-saved-1280-dark.png` - photo import of a schedule: the
  preview of the user's own queue (Volyn, queue 1.1, real published table) and the saved day marked
  "from photo"; captured with the local server running the shipped models.

## How to re-capture

The app runs as a web build, so the shots are reproducible:

```powershell
cd app
$env:CI = '1'; npm.cmd run web -- --port 8090
```

Set the viewport explicitly: phone shots 360x780 at DPR 2 (720x1560), the desktop shot 1280x900 at
DPR 1; switch light/dark with the OS or the browser's `prefers-color-scheme` emulation. Shot #3 needs
the live API: capture it from the deployed Pages build, or serve `app/dist` locally and allow
cross-origin requests in the capture browser (the live API sends no CORS headers for `localhost`).

Use the demo mode for the states that are hard to reproduce by hand:

- `http://localhost:8090/?demo=1` - deterministic Kyiv data, queue `19.1`, fixed clock `10:00`.
- The demo panel (button "Демо" / "Demo" in the top right corner, or `Shift+D`) has four steps:
  `1. Графік` / `1. Normal day`, `2. Зміна графіка` / `2. Schedule change`,
  `3. Екстрене` / `3. Emergency`, `4. Офлайн` / `4. Offline`.

Rules for every shot:

- Ukrainian by default; the desktop shot #4 is in English (Settings, Language), so both languages
  are visible and the jury can read one full screen without translation.
- Both themes have to be visible on the page: the current set has 3 dark phone shots and 5 light
  ones, including the desktop shot.
- The source line and the time of the last update have to be visible in the schedule shots
  (#3 and #4), because honesty about freshness is part of the product. The other shots show
  screens or scroll positions without that line.
- No personal data, no real names, no addresses of a living person.
- No emoji in the interface and nothing that suggests the app is a chatbot.

## Video

The video is recorded separately, from the same demo mode, following
[docs/video/script.md](../video/script.md). Length target: 2 minutes 40 seconds to 2 minutes
55 seconds (the limit is 2-3 minutes).
