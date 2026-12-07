# app/ (Expo client)

One codebase for Android, iOS and the web (PWA). Expo SDK 58, React Native 0.88, TypeScript strict, expo-router.

## Run

```powershell
cd app
npm.cmd install
$env:CI = '1'; npm.cmd run web -- --port 8090          # web dev server (runs preweb to copy ONNX + WASM assets)
npx.cmd tsc --noEmit                                   # typecheck
npx.cmd expo lint                                      # lint
npx.cmd jest                                           # tests
npm.cmd run build:web                                  # static web build in dist/ (runs prebuild:web)
```

On the development machine Metro in watch mode hangs at "Starting Metro Bundler"; with `CI=1` it starts in about a minute, but reloads are off, so restart it after changes. Native modules (camera, onnxruntime) need a development build (`eas build --profile development`), Expo Go is not enough.

## Web build and deploy

`npm run build:web` exports the static PWA to `dist/` (`expo export --platform web` after copying the ML assets). The API address is inlined at build time from `EXPO_PUBLIC_API_URL` (default `http://localhost:8000`, see `src/config.ts`):

```powershell
$env:EXPO_PUBLIC_API_URL = 'https://your-server.example'
npm.cmd run build:web
```

- Host `dist/` on any static host (Cloudflare Pages, Netlify, GitHub Pages); the client needs no server-side runtime.
- On the server set `SVITLO_CORS_ORIGINS` to the deployed web origin (comma-separated), otherwise the browser blocks API requests.
- Web Push also needs VAPID keys in `.env` (`server\.venv\Scripts\python.exe -m server.cli vapid-init`) and HTTPS on the web origin.
- `?demo=1` opens the deterministic demo scenario without an account, which is convenient for a quick demo link.
- Checked: the `EXPO_PUBLIC_API_URL` default and the `build:web` script name come from `src/config.ts` and `package.json`; a full build and a real deploy were not run in this check.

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
