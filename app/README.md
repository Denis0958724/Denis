# app/ (Expo client)

One codebase for Android, iOS and the web (PWA). Expo SDK 58, React Native 0.88, TypeScript strict, expo-router.

## Run

```powershell
cd app
npm.cmd install
$env:CI = '1'; npx.cmd expo start --web --port 8090   # web dev server
npx.cmd tsc --noEmit                                   # typecheck
npx.cmd expo lint                                      # lint
npx.cmd jest                                           # tests
npx.cmd expo export --platform web                     # static web build in dist/
```

On the development machine Metro in watch mode hangs at "Starting Metro Bundler"; with `CI=1` it starts in about a minute, but reloads are off, so restart it after changes. Native modules (camera, onnxruntime) need a development build (`eas build --profile development`), Expo Go is not enough.

## Layout

| Path | Owner | What |
|---|---|---|
| `src/app/` | frontend | Routes (expo-router). `(tabs)/` has Сьогодні, Графік, Пристрої, Налаштування; `onboarding/` the first-run flow. |
| `src/components/ui/` | frontend | Base components on design tokens. |
| `src/theme/` | design | `tokens.ts` (mirror of `design/tokens.json`), `ThemeProvider`, scheme selection. |
| `src/icons/` | design | `glyphs.ts` is generated from `design/icons/*.svg` by `node design/scripts/build-icons.mjs`. |
| `src/features/` | frontend | Screen logic and stores (settings, schedule, devices). |
| `src/domain/` | coord | Domain types and functions from `docs/CONTRACTS.md`. |
| `src/planner/` | coord | Charging planner, pure functions with tests. |
| `src/ml/` | ml-vision | On-device ONNX inference. |
| `src/api/` | frontend | Server client; generated types in `src/api/generated/`. |
| `src/storage/` | frontend | Key-value storage: expo-sqlite on mobile, localStorage on web. |
| `src/i18n/` | frontend | i18next setup. Strings live only in `locales/uk.json` and `locales/en.json`. |

Rules: colors only from `src/theme/tokens.ts`, strings only from `locales/`, font Onest (bundled in `assets/fonts/`, OFL), digits with `tabular-nums`.
