# Svitlo-Planer (Світло-Планер)

An offline-first utility app and schedule backend for people in Ukraine dealing with planned and sudden power outages. Built from one codebase for Web (PWA), Android, and iOS.

Submitted to **Arbiter Hacks V1** (General Track).

- **Demo video (2:30):** https://youtu.be/KNfNNrCvOHk
- **Live web app:** https://svitlo-planer.pages.dev/?demo=1&lang=en (demo data, English interface; `lang=uk` for Ukrainian, which is the default)
- **Android APK:** https://drive.google.com/file/d/1qVS2AenKNjfigIdFhZX0a2-yUlbju4y-/view?usp=sharing (same file on Expo: https://expo.dev/artifacts/eas/Hv7-5_KJQh784RQZfBMjDK2qj--AuIyE-tteQ5W9KL0.apk)
- **Devpost:** https://devpost.com/software/svitlo-planer

## What it does

- **Outage schedules in one format:** Tracks official regional schedules (`schedule`, `waiting`, `emergency` statuses; `on`, `off`, `maybe` slots) with change history, diff summaries, address-to-queue lookup where utilities publish open directories (Kyiv city and Dnipropetrovsk Oblast), and an offline 24-hour manual schedule editor for manual/photo regions.
- **Charging planner:** Given your devices (powerbank, power station, laptop, router, UPS, lamp, etc.), capacities, charge rates, outlet power limit, and power chains (for example, a router powered by a powerbank), builds a concrete step-by-step plan of what to charge, when, and to what target before the next outage.
- **Sudden outage monitoring:** Combines official schedule emergency status, verified official utility Telegram channels (`t.me/s/`), optional air-raid alert risk signals (`alerts.in.ua`), and anonymous crowd reports (capped at `suspected`; `confirmed` requires an official source; local report persisted with 3-hour TTL and removable via "Delete all data").
- **On-device photo recognition, text classification, and personalization (ML):** Shipped ONNX models for device type classification ([docs/models/device_type.md](docs/models/device_type.md), 4.4 MB INT8) and charge level reading ([docs/models/charge_reader.md](docs/models/charge_reader.md), LED bars + 7-segment displays/screenshots, calibrated autosave guards), optional explicit-consent server fallback (`POST /v1/infer/*`, only when the user taps "Recognize on the server"), a schedule-table photo parser ([docs/models/schedule_image_parser.md](docs/models/schedule_image_parser.md)) that runs on the server for the photo import in the Schedule tab, utility outage message classifier ([docs/models/outage_text.md](docs/models/outage_text.md)), and per-device energy parameter estimation ([docs/models/personal_energy.md](docs/models/personal_energy.md)).
- **Offline-first and private by default:** No account is required: every feature works without sign-in, and there are no phone numbers, no location tracking, no ads and no third-party analytics. Devices, charge history, manual schedules, and caches stay on your device; the backend runs without HTTP access logs so client IP addresses are never written to disk. An optional Google sign-in (Firebase Auth + Firestore, enabled when the Firebase project is configured) syncs only the device list, region/queue, language, theme and reminder lead time to the user's private document; the street address and photos are never uploaded.
- **Interactive demo mode:** Open the web app with `?demo=1` for a deterministic 4-step scenario (normal schedule, schedule change + push preview, emergency outage, offline cache) backed by a persistent snapshot that automatically restores real user data when reopening without `?demo=1`.

## Screenshots

Real frames from the app (web build, 360 px and desktop, light and dark themes), not mockups. The full set and the rules for re-capturing are in [docs/devpost/screenshots.md](docs/devpost/screenshots.md).

| Today | Schedule week | Devices |
|---|---|---|
| ![Today](design/screens/demo-changed-360-dark.png) | ![Schedule week](design/screens/schedule-week-360-light.png) | ![Devices](design/screens/T-019-devices-360-light.png) |

| Device recognition | Emergency state (desktop) | Onboarding |
|---|---|---|
| ![Device recognition](design/screens/T-018-recognized-360-dark.jpg) | ![Emergency](design/screens/demo-emergency-1280-light.png) | ![Onboarding](design/screens/onboarding-360-light.png) |

## Repository layout

| Path | Description |
|---|---|
| `app/` | Expo (React Native + TypeScript + expo-router) client for Web (PWA), Android, and iOS. Includes the pure TypeScript charging planner (`app/src/planner/`) and on-device `personal_energy` estimator (`app/src/planner/personal/`). |
| `server/` | FastAPI + SQLite + APScheduler backend: official regional parsers (`server/parsers/`), polite RFC 9309 HTTP client (`server/http_client.py`), schedule diff and version history, Expo Push + Web Push (VAPID), address lookup (`server/address.py`), and sudden outage monitoring (`server/outage/`). |
| `ml/` | Dataset curation scripts, synthetic generators, and training pipelines for the on-device vision models and server text classifier. |
| `design/` | Design tokens (`design/tokens.json`), custom SVG icon set, and screen checks. |
| `docs/` | Cross-zone contracts ([docs/CONTRACTS.md](docs/CONTRACTS.md)), planner specification ([docs/PLANNER.md](docs/PLANNER.md)), honest regional coverage ([docs/COVERAGE.md](docs/COVERAGE.md)), privacy policy ([docs/PRIVACY.md](docs/PRIVACY.md)), QA plan ([docs/QA.md](docs/QA.md)), and dataset/model cards. |

## Architecture at a glance

```
official regional sources (utility sites, Telegram, YASNO, Ukrenergo)
        |   one polite parser per source: robots.txt (RFC 9309), >=5 s per host, cache
        v
server/  FastAPI + SQLite + APScheduler
         normalize -> version hash -> diff summary -> push notification
         /v1/regions  /v1/schedule  /v1/schedule/history  /v1/outage/*
         /v1/address/*  /v1/push/*  /v1/catalog/devices  /v1/infer/*
         |
         | HTTPS, offline-first cache on the client
         v
app/     Expo + React Native + TypeScript (web PWA, Android, iOS)
         Zustand state, localStorage / expo-sqlite persistence
         pure-TS charging planner + personal_energy estimator
         on-device ONNX (device_type, charge_led, digits)
         expo-notifications local scheduling, Expo Push and Web Push
```

## Regional coverage (honest status)

Official sources are read politely (honest User-Agent, `robots.txt` respected per RFC 9309, minimum 5-second pause per host, no bot-protection bypass, no third-party DTEK scraping mirrors). Full details live in [server/SOURCES.md](server/SOURCES.md) and [docs/COVERAGE.md](docs/COVERAGE.md).

- **Automatic official parsers live in the server registry (11 regions, 12 sources):** Kyiv city (YASNO), Dnipropetrovsk Oblast (DTEK DnEM and CEK via YASNO), Lviv Oblast (`api.loe.lviv.ua`), Kharkiv Oblast (`oblenergo.kharkiv.ua` RSS), Zaporizhzhia Oblast (`zoe.com.ua`), Mykolaiv Oblast (`off.energy.mk.ua`), Rivne Oblast (`roe.vsei.ua`), Chernivtsi Oblast (`oblenergo.cv.ua`, today and `?next`), Khmelnytskyi Oblast (`hoe.com.ua`), Cherkasy Oblast (`cherkasyoblenergo.com`, 2-step list + detail merge), Ivano-Frankivsk Oblast (`be-svitlo.oe.if.ua`, 12 subqueues).
- **Manual / photo-schedule regions:** Regions whose utility sites are behind anti-bot challenges, disallow crawlers in `robots.txt`, require form POST with tokens/CAPTCHA, or publish schedules only as PNG tables (Kyiv Oblast, Odesa, Donetsk, Vinnytsia, Poltava, Zhytomyr, Zakarpattia, Volyn, Sumy, Chernihiv, Ternopil, Kirovohrad, Kherson, Luhansk) remain usable via manual queue selection and the offline 24-hour manual schedule editor; in the Schedule tab a photo of a published table can also be imported, parsed on the server and confirmed by the user before it is saved as a day marked "from photo" (model 3, `docs/models/schedule_image_parser.md`).

## Models and measured results

Five models, each with a model card in [docs/models/](docs/models/). Targets are the ones the project set for itself; numbers below are measured on held-out splits; see the cards for caveats (Model 3's test split was scored after each improvement round).

| Model | Runs | Measured result | Target | Status |
|---|---|---|---|---|
| `device_type` | on device | top-1 **0.752**, top-3 **0.933**, balanced 0.747 on 314 clean real photos (shipped 2026-12-07) | 0.90 top-1 | below |
| `charge_reader` | on device | LED bars **13/13** exact on real bars, 17/18 within one segment; digits **0.900** char accuracy on 3 single-line real displays, **0.800** on 55 real seven-segment displays | LED 0.90, digits 0.95 | LED met, digits below |
| `schedule_image_parser` | server | **98.7 %** of cells and **91.7 %** of whole queues on 52 held-out tables (scored after each of six improvements, so optimistic); **84.3 %** of cells on 25 fresh unseen images, measured once before the last two fixes; 98.1 % over all 240 tables (all splits, server mode) | 97 % of cells | met on the held-out split; gaps in whole queues on Chernihiv cards and Khmelnytskyi grids, and Zakarpattia grid cells |
| `outage_text` | server | macro-F1 **0.876** on 136 newest posts of known providers, **0.636** on 262 posts of 3 fully held-out providers | 0.9 type, 0.85 queues/time | partially |
| `personal_energy` | on device | median runtime error 32.9 % with catalog priors only -> **2.8 %** after 12 measurements (400 simulated users) | - | simulation |

The honest weak points are written in the cards: rare device classes are scarce in openly licensed data, the real charge test sets are small, Model 3 has no Khmelnytskyi tables in its test split, and Model 4 falls back to `offtopic` on one-line notices from unseen providers.

## Datasets and licenses

Every image or text is a manifest row with source URL, license, author, class, label and split. Full attribution: [docs/DATA_ATTRIBUTION.md](docs/DATA_ATTRIBUTION.md); per-dataset details in [docs/datasets/](docs/datasets/).

- **D1 device type**: 2,172 photos (1,546 train / 298 validation / 328 test), 2,167 open-licensed and 5 participant home photos: Open Images V7 (1,141, CC BY 2.0), Wikimedia Commons (783, CC0 / CC BY / CC BY-SA / public domain), Flickr CC BY 2.0 via CommonCatalog (153), GIZ e-waste (90, CC BY 4.0).
- **D2 charge indicators**: 21 real LED photos (14 test / 6 train / 1 validation) and 61 real display photos (55 MIT blood-pressure monitors used as a digit benchmark, 4 open device displays, 2 participant displays).
- **D3 schedule images**: 240 real schedule tables from 6 utilities with cell-level annotations.
- **D4 outage messages**: 1,700 posts from 14 providers and 20 official channels, split by time and by provider.

Training also uses programmatically generated synthetic renders (no product photos, no marketplace images). One experiment used 1,060 web images of unknown license for training only; it did not improve the model and is not shipped, not used in validation or test, and not redistributed.

## Local development

### Prerequisites

- Python 3.11+ (tested with Python 3.12)
- Node.js 20+ (tested with Node 22)

### 1. Run the backend (`server/`)

From the repository root:

```powershell
# Windows (PowerShell)
python -m venv server/.venv
server\.venv\Scripts\python.exe -m pip install -r server/requirements-dev.txt
# Optional, for recognising schedule photos on the server (/v1/infer/*);
# without it those routes answer 503 infer_not_configured and everything else works
server\.venv\Scripts\python.exe -m pip install -r server/requirements-infer.txt

# Fetch all registered official sources once into server/cache/svitlo.db
server\.venv\Scripts\python.exe -m server.cli poll --all

# Start the API (without access logs)
server\.venv\Scripts\python.exe -m server.cli serve --port 8000
```

```bash
# Linux / macOS
python3 -m venv server/.venv
server/.venv/bin/pip install -r server/requirements-dev.txt
server/.venv/bin/pip install -r server/requirements-infer.txt   # optional: schedule photos on the server
server/.venv/bin/python -m server.cli poll --all
server/.venv/bin/python -m server.cli serve --port 8000
```

OpenAPI docs are served at `http://127.0.0.1:8000/docs` and the schema at `http://127.0.0.1:8000/openapi.json` (exported snapshot in `server/openapi.json`). See [server/README.md](server/README.md) and [.env.example](.env.example) for configuration (VAPID Web Push keys, `ALERTS_IN_UA_TOKEN`, background scheduler).

### 2. Run the web client (`app/`)

```powershell
cd app
npm.cmd install
$env:CI = '1'; npm.cmd run web -- --port 8090
```

On Linux / macOS:

```bash
cd app
npm install
npm run web -- --port 8090
```

(`npm run web` and `npm run build:web` run `scripts/copy-ml-assets.mjs` first so on-device ONNX models and the WASM runtime are copied into `public/models` and `public/ort`; calling `npx expo start --web` directly skips that step on a fresh clone.)

Static production web (PWA) build:

```bash
cd app
npm run build:web
```

See [app/README.md](app/README.md) for architecture details and [docs/BUILD_MOBILE.md](docs/BUILD_MOBILE.md) for Android APK and iOS cloud builds via Expo EAS Build.

**On iPhone and iPad** the app is used as a web app installed from Safari (a native App Store build needs a paid Apple developer account, which the project does not have). Open the web build in Safari, tap **Share**, then **Add to Home Screen**; the Settings screen shows this hint on iOS, because iOS has no install prompt. Installed this way it opens full screen, keeps working offline through the service worker, and can receive web push notifications on iOS 16.4 or later (Safari allows web push only for apps added to the Home Screen; before that the Settings screen says so instead of reporting an error). What we checked: the iOS meta tags and the 180 px Home Screen icon in the build, and the Settings hint and notification status in Chromium emulating an iPhone. Not checked yet: a real iPhone and Safari itself.

### 3. ML tools (optional, `ml/`)

The app and the server use the exported models from `ml/models/` (see `docs/models/`); the training and data code is only needed to reproduce or retrain them. Datasets, fonts and training runs are not in git (`data/` and `ml/runs/` are ignored); the model cards name the data sources, seeds, generators and metrics.

```powershell
# Python 3.12. The CUDA build of torch is only needed for training; inference uses onnxruntime.
python -m venv ml\.venv
ml\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
ml\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt

# Open-licensed fonts (SIL OFL) for the synthetic text, downloaded to data/fonts/
cd ml
.venv\Scripts\python.exe -m synth.fonts

# Regenerate a synthetic set from its documented seed, e.g. the LED set led_v2 (10 x 6000)
.venv\Scripts\python.exe -m synth.make_shards led --name led_v2 --shards 10 --per-shard 6000 --seed 20261204 --honest-led
```

Real photos used for evaluation come from the sources listed in `docs/datasets/` and `docs/DATA_ATTRIBUTION.md`; they are downloaded locally and never committed.

## Tests and checks

```powershell
# Backend and Model 4 tests and lint
server\.venv\Scripts\python.exe -m pytest server/tests ml/text/test_outage_text.py
server\.venv\Scripts\python.exe -m ruff check server ml/text --config server/pyproject.toml

# Frontend tests, typecheck, and lint
cd app
npx.cmd jest
npx.cmd tsc --noEmit
npx.cmd expo lint

# ML unit and synthetic-data acceptance tests (requires the sets in data/synth, see above)
cd ml
.venv\Scripts\python.exe -m unittest discover tests
.venv\Scripts\python.exe -m tests.acceptance_synth_charge
```

## Deploying the server with Docker

**Live server:** the public API runs at https://svitlo-planer.onrender.com/docs (interactive API docs; health check `/v1/health`) on Render's free plan, built from [server/Dockerfile](server/Dockerfile) with `INSTALL_INFER=1`. On that plan the server sleeps after 15 minutes without requests, so the first request after a pause can take up to about a minute, and its disk is temporary (see the storage note below). The web app built against it is live at https://svitlo-planer.pages.dev (Cloudflare Pages, see [deploy/cloudflare/README.md](deploy/cloudflare/README.md)). The server has its VAPID keys, but Web Push delivery is not verified end to end, and on the free plan it is not reliable: a sleeping server does not poll the sources, and subscriptions are lost when it restarts.

The backend container in [server/Dockerfile](server/Dockerfile) runs as non-root `uid 1000`, listens on `PORT` (default `7860`; hosts such as Render set their own), bundles the pure-Python `outage_text` Model 4 weights (~1.25 MB, zero extra ML packages), starts with background schedule polling enabled (`SVITLO_SCHEDULER=1`), and disables HTTP access logging.

```bash
# Build lean default image from the repository root (/v1/infer/* responds 503)
docker build -f server/Dockerfile -t svitlo-server .

# Optional: build with ONNX server-side photo recognition (/v1/infer/* enabled)
docker build -f server/Dockerfile --build-arg INSTALL_INFER=1 -t svitlo-server-infer .

# Run locally on port 7860
docker run --rm -p 7860:7860 \
  -e SVITLO_CORS_ORIGINS=https://your-web-app.example \
  svitlo-server
```

**Storage and persistence note:** If `SVITLO_DB` is not explicitly set, the container automatically stores SQLite at `/data/svitlo.db` when a writable `/data` mount is present, and otherwise falls back to `/tmp/svitlo/svitlo.db`. On a host without persistent storage mounted at `/data` (such as Render's free plan), `/tmp` is ephemeral and wiped on restart or sleep: schedule caches repopulate automatically on startup via `SVITLO_SCHEDULER=1`, but stored push subscriptions and recent crowd reports are cleared on restart unless persistent `/data` storage (or `-v svitlo-data:/data`) is attached or clients periodically re-register push subscriptions.

To enable Web Push or live air-raid alert status, pass `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT`, and `ALERTS_IN_UA_TOKEN` as container secrets.

## Privacy

- No account is required. Without sign-in we collect no names, phone numbers, email addresses or GPS location. The optional Google sign-in stores only the Google account identifier, email, display name and one private sync document (device list, region/queue, language, theme, reminder lead time); street address, building ID and photos never go there.
- Devices, charge history, and personal energy estimates stay on the user's device. Charge history and manual schedules are not synced even when signed in.
- Address lookup uses POST JSON requests only; queries are never written to server logs or databases, and the app stores only opaque building IDs.
- Full policy: [docs/PRIVACY.md](docs/PRIVACY.md).
