# Svitlo-Planer - Arbiter Hacks V1

**Track:** General Track
**Repository:** `<REPOSITORY_URL>`
**Demo video:** `<VIDEO_URL>`
**Live demo:** `<DEMO_URL>`
**Android build:** `<APK_URL>`

The four placeholders above are filled in by the project owner when the submission is created.
Everything below is written from the state of the repository.

---

## Inspiration

Ukraine runs rolling hourly blackout schedules. The schedule for a given queue is published in
advance and then rewritten during the same day: on 2026-12-02 the Kyiv city schedule for queue
`3.1` was replaced twice within twenty minutes. A person with a power station, a power bank, a
router and a laptop has to answer three questions every morning: what can I charge right now,
how long will each device last without mains power, and what do I do when the schedule changes
while I am asleep.

The answer is usually spread across a dozen unofficial Telegram channels, screenshots and
comments. The official information exists, but it is published per utility company, per region
and often only as an image of a table.

We built the tool that a person in Ukraine would want during an outage: it reads the official
schedules, notices when they change, and turns them into a concrete charging plan that works
offline.

## What it does

- **One schedule, one format.** The backend reads official regional sources and normalizes them
  into a single schedule format with three states per slot (`on`, `off`, `maybe`) and three day
  states (`schedule`, `waiting`, `emergency`). 11 regions (12 official sources) are read
  automatically today; 4 regions publish schedules only as images; 10 regions have no
  crawlable official source and stay manual; the full table for all 26 regions is in
  [docs/COVERAGE.md](docs/COVERAGE.md).
- **Change detection.** Every published version is hashed over its content, so a rewritten
  schedule produces a new version, a diff summary and a push notification. The history of
  versions is kept, which is what lets the app show "changed at 13:40" with the old window
  struck through once.
- **Address to queue lookup.** Where the utility publishes an open directory, the app finds the
  queue for a building address (Kyiv city and Dnipropetrovsk Oblast today). Only opaque
  building IDs are stored, and the query itself is never logged.
- **Charging planner.** Given the devices, their capacities, charge rates, power chains (a
  router powered by a power bank), the socket limit and the next 24-48 hours of outage
  windows, the planner produces an ordered list of actions: what to plug in, when, and up to
  what level, each with a one-line reason. It also answers "how long will the router last".
- **Sudden outages.** Emergency states from the official schedule, posts from official utility
  Telegram channels, optional air-raid alert risk signals and anonymous crowd reports are
  merged into one status. A `confirmed` state always requires an official source; crowd
  reports can only raise it to `suspected`.
- **Photo recognition.** A photo of a device gives its type and charge level: LED indicator
  bars, digital screens and battery screenshots. A photo of a published schedule table is
  parsed into the same schedule format the automatic parsers produce.
- **Offline by design.** The last schedule, the devices, the plan and the local notifications
  are stored on the device and keep working when the network is gone, which is exactly when
  they matter most. No accounts, no phone numbers, no ads, no third-party analytics.

## How we built it

### One codebase for web, Android and iOS

The client is Expo (React Native 0.88, SDK 58) with TypeScript and expo-router, so the web
(PWA), Android and iOS builds come from the same source. State is Zustand, server data is
TanStack Query with an offline-first policy and a disk cache, storage is expo-sqlite with a
key-value layer for the schedule cache. Notifications are expo-notifications (local, scheduled
from the cached schedule) plus Expo Push and Web Push with VAPID for schedule changes. Inference
runs through ONNX Runtime (`onnxruntime-web` in the browser, `onnxruntime-react-native` on
native, with a server-side fallback for the cases where a native runtime is not available).
The fallback never runs by itself: the screen offers a "recognise on the server" action, the
photo is processed in memory and is never written to disk or to logs.

### The backend

FastAPI with SQLite and APScheduler. Each official source has its own parser in
`server/parsers/`, all registered in one place and all backed by a saved fixture and tests.
The HTTP client is deliberately polite: it sends an honest User-Agent, respects `robots.txt`
per RFC 9309, pauses at least five seconds per host, caches responses and never bypasses a
bot challenge. We do not use third-party mirrors of DTEK data because that data is obtained by
circumventing the utility's protection.

The API is a small versioned surface (`/v1/regions`, `/v1/schedule`, `/v1/schedule/history`,
`/v1/outage/status`, `/v1/address/*`, `/v1/push/*`, `/v1/catalog/devices`, `/v1/infer/*`),
described in [docs/CONTRACTS.md](docs/CONTRACTS.md) and served as OpenAPI.

### The charging planner

The planner is a deterministic, explainable algorithm in pure TypeScript
([app/src/planner/](app/src/planner/), specification in [docs/PLANNER.md](docs/PLANNER.md)), not
a model. It works on the next 24-48 hours of outage windows, sorts loads by priority
(connectivity first, then light, then work and study), and greedily assigns charge windows
while respecting the socket power limit, charge curves above 85 %, and power chains. Every
action carries a reason key that the UI renders in one line ("because the next window of
mains power is at 06:00"). It is covered by 249 tests, including table-driven cases built from
real schedules of four utilities.

Two modes change the behaviour: `economy` when the device reports a low battery, and
`emergency` when an unplanned outage of unknown duration is confirmed, where the plan keeps the
router alive and drops everything else.

### The models

Five models, each with its own dataset card and model card in [docs/models/](docs/models/) and
[docs/datasets/](docs/datasets/). Four are finished and measured, one is in training; the
numbers below are only the ones we actually measured.

**Model 4 - `outage_text` (server, ONNX).** Classifies a post from an official utility channel
into five types (`new_schedule`, `schedule_change`, `emergency_outage`, `restoration`,
`offtopic`) and extracts queues, start and end times, region, places and date references.
Features are 16 023 sparse TF-IDF features (word 1-2 grams, character `char_wb` 3-5 grams,
a separate head vector, plus 23 hand-built structural features), and the classifier is a
balanced multinomial logistic regression exported to ONNX (320 KB, opset 17). A pure-Python
sparse fallback with the same weights runs in the minimal container without any ML dependency.

| Split | n | Accuracy | Macro-F1 | Weighted-F1 |
|---|---:|---:|---:|---:|
| val (temporal, known providers) | 204 | 0.9412 | 0.9163 | 0.9406 |
| test (new posts, known providers) | 136 | 0.9485 | 0.8760 | 0.9481 |
| test (three fully held-out providers) | 262 | 0.8321 | 0.6356 | 0.8150 |

Entity extraction, end-to-end with the predicted class (exact match, F1): `QUEUE` 0.9926,
`START` 0.9959, `END` 0.9969, `REGION` 0.9179, `DATE_REF` 0.8687, `PLACE` 0.4865. Inference
takes 4.55 ms per post on CPU.

The held-out-provider number is the honest weak point: on one-line notices such as "we
received a new order, see the schedule on our site" the model falls back to `offtopic`, because
almost every training example of a schedule change contains a table or a queue number. We
would rather publish that gap than hide it behind a favorable split.

**Model 5 - `personal_energy` (on device, no training).** A Bayesian update, not a neural
network: from the user's own measurements ("80 % to 35 % in five hours with the router") it
estimates how long the device really lasts and how fast it really charges, and reports its own
uncertainty. The prior is the device catalog, the posterior is updated in log space with
Cauchy reweighting so one wrong reading cannot move the estimate, and measurements decay in
weight over 120 days. It runs offline and the measurements never leave the phone.

On 400 simulated users with a fixed seed, the median relative error of the runtime forecast
falls as measurements accumulate:

| Measurements | Median error | 90th percentile |
|---:|---:|---:|
| 0 (catalog only) | 32.9 % | 76.8 % |
| 1 | 13.2 % | 48.6 % |
| 3 | 6.5 % | 21.0 % |
| 12 | 2.8 % | 7.0 % |

This is a simulation, not real batteries; the assumptions (log-normal spread, constant load)
are written down in [docs/models/personal_energy.md](docs/models/personal_energy.md).

**Model 2 - `charge_reader` (on device, two ONNX models).** Reading a charge level from a photo
has three different failure modes, so it is two small models with one shared contract: a
MobileNetV3-Small with two heads (`charge_led.onnx`, 7.27 MB FP32) counts the lit segments of
an LED bar and the total number of segments, and a convolutional CRNN with CTC
(`digits.onnx`, 2.52 MB INT8) reads the percentage on a seven-segment display or on a battery
screenshot. Both run on the device; the server fallback is only reachable after an explicit
user action (see Privacy).

Training used only synthetic renders (60 000 LED strips and 140 000 display frames generated
programmatically), and the real photos were kept strictly for testing.

| Model | Real test set | Result | Classical baseline |
|---|---|---|---|
| `charge_led`, exact lit segments | 13 real LED bars | **13/13 (1.0000)** | 10/13 (0.7692) |
| `charge_led`, all unique real bars (lit = 0, 2, 3, 4, 5) | 18 photos | **17/18 (0.9444)** exact, 18/18 within one segment | 12/18 (0.6667) |
| `digits`, real single-line displays | 3 photos | 2/3 exact sequences, **0.9000** character accuracy | - |
| `digits`, real seven-segment displays | 55 photos | **0.8000** character accuracy | - |

On synthetic validation the LED model reaches 0.9440 exact and 0.9833 within one segment, the
display model 0.9850 exact sequences on displays. Inference takes 9.92 ms per frame on CPU.

Two things we keep visible: the real test set is small (18 LED photos and 3 real device
displays), and static INT8 quantization broke the LED model (0.9440 -> 0.4177), so it ships in
FP32 at 7.27 MB, under the 15 MB limit.

**Model 1 - `device_type` (on device, ONNX).** Ten classes (power bank, power station, laptop,
smartphone, tablet, router, UPS, rechargeable lamp, 12 V battery, other), transfer learning from
a MobileNetV3-Large with the convolutional weights quantized to INT8 (4.4 MB, under the 15 MB
limit). Static activation quantization was rejected because it cost 6 to 18.5 points on
validation, far above the 1-2 point rule we set ourselves.

On the held-out test split of 264 real photos the model reaches **top-1 0.746**, **top-3
0.921**, balanced accuracy 0.744 and a calibration error of 0.105. The target of 0.90 top-1 is
**not met**: the rare classes are simply missing from openly licensed data (11 power station
and 22 UPS photos in training). What the app does with that is more important than the number:
below the confidence threshold of 0.65 the screen asks the user to choose, and offers the three
most likely types - with top-3 at 0.92, the correct type is almost always among them. The
remaining confusions are honest ones: a black UPS box looks like a router, a phone in a hand
looks like a power bank.

**Model 3 - `schedule_image_parser` (on device, in training).** Parsing a schedule table image
into the same format the automatic parsers produce. The dataset of 240 real tables from 6
utilities is built and documented, the training and export pipeline exists, and the measured
metrics will be published in `docs/models/schedule_image_parser.md` when the run finishes. We
do not quote numbers we have not measured.

### Datasets and licensing

We collect only what we are allowed to use, and every image or text has a manifest row with
its source URL, license, author, class, label and split.

- **D1 device type**: 1955 reviewed photos (1712 in the main manifest plus 243 from the image
  search) from Open Images V7 (CC BY 2.0, human-verified labels and boxes) and Wikimedia
  Commons files verified as CC0, CC BY, CC BY-SA or public domain - 13 different license
  variants in total. 10 classes, duplicate removal by sha256 and perceptual hash, face
  detection as a rejection filter, and a split by photographer (733 train, 163 validation, 164
  test groups) so that near-duplicate shots of the same series cannot land in both train and
  test.
- **D2 charge indicators**: 27 real LED indicator strips and 114 real digital displays, plus a
  test set of real seven-segment displays from a public dataset (MIT). Synthetic variants are
  generated programmatically, not scraped.
- **D3 schedule images**: 240 real schedule tables published by 6 utilities, with cell-level
  annotations produced by color and grid analysis and checked against overlays.
- **D4 outage messages**: 1700 posts from 14 utility channels and Ukrenergo, split by time and
  by provider. Three providers are held out entirely, and their posts never appear in training
  or validation.

We do not use photos from marketplaces or vendor product pages. Labels for D4 were produced by
deterministic rules and assisted review, not by human annotators, and a blind re-check of a
15 % sample found about 5.5 % type errors; that noise is part of the measured numbers.

One dataset has a weaker provenance and we state it plainly: to cover classes that are rare in
openly licensed sources (power stations, UPS units, 12 V batteries, rechargeable lamps) we also
collected 1715 images from ordinary image search results whose license is unknown. They are
used for training only, never for validation or testing, they are not redistributed (not in the
repository, not in this submission, not in the video), and the model cards say so next to the
measured metrics.

### Privacy

There are no user accounts. Device data, charge history and personal estimates stay in the
local SQLite database. The backend runs with HTTP access logging disabled, so client IP
addresses are never written to disk. Address lookup uses POST JSON, and the query is never
written to logs or databases. Photos are processed on the device; the server-side recognition
fallback only runs when the user explicitly taps "recognise on the server", the image is
handled in memory and is not written to disk or to logs. The policy is in
[docs/PRIVACY.md](docs/PRIVACY.md).

### Tests

As of 2026-12-03: 254 backend tests and 408 client tests, a strict TypeScript configuration
and a clean lint run. Schedule parsers are tested against saved fixtures, the planner against
real schedules, and the models against a held-out test split that is never used for tuning.

## Challenges we ran into

- **The official data is not uniform.** Every utility publishes differently: JSON for one,
  an RSS feed for another, a two-step list-and-detail API for a third, an HTML table for a
  fourth, and PNG images for a fifth. Several utilities have no crawlable source at all
  because they forbid crawlers in `robots.txt`, require a token-bearing form, or sit behind an
  anti-bot challenge. We decided not to work around any of those and instead keep those
  regions usable through manual queue selection and photo import, documented honestly in the
  coverage table.
- **A schedule is not a document.** The same queue is published in several shapes, queues are
  renamed, a day can switch between "schedule published", "not published yet" and "emergency",
  and one utility publishes two grids of 12 hours that have to be merged. Every parser ends
  up with its own edge cases, and the version hash had to include the day status, otherwise a
  switch from "waiting" to "emergency" produced no new version and no notification.
- **The data label is not the data.** Reading the charge level from a photo has three different
  failure modes: counting lit LED segments, reading digits on a seven-segment display, and
  reading a battery percentage from a screenshot. For the display mode we generate synthetic
  seven-segment renders and train a small CRNN, because there are almost no real examples.
- **A native ONNX runtime on Expo is not ready.** `onnxruntime-react-native` does not build out
  of the box on the current Expo SDK, so the browser runtime and the server-side fallback
  carry the first release, and the native build follows.
- **Nobody can read the schedules from one screenshot.** The queue headers are text in
  different layouts, the hours are columns with different widths, and some utilities publish
  a table where the cell meaning is only in the fill color. We detect the grid geometrically
  and classify cells, and the accuracy is still below the 97 % target on the hardest layouts.

## Accomplishments that we are proud of

- The whole schedule pipeline is honest about its limits: 26 regions are classified as
  automatic, photo-based, manual or unavailable, each with the reason, the date it was checked
  and the fixture that proves it.
- The planner is a pure function with a one-line reason for every action, and it still explains
  itself when the schedule changes under it.
- The offline path is not a fallback bolted on at the end: the schedule cache, the device
  database, the local notification scheduler and the planner all work with the network off,
  and the demo mode (`?demo=1`) can show exactly that state.
- The version history of a schedule is a product feature, not a log: the app shows what
  changed, when, and the previous window struck through once.
- The model cards state the failures, not just the scores.

## What we learned

- **Data collection is the hard part, not the model.** Every hour spent on a training script
  was worth less than the hours spent deciding what counts as a labeled example and whether
  its license allows us to use it.
- **Honest splits change what you can claim.** Splitting by source instead of at random turned
  a good-looking score into a much worse and much more useful one, because it showed exactly
  where the model breaks.
- **Offline is a different product.** If the network is gone exactly when the user needs the
  plan, then the cache, the local notifications and the recomputation of the plan are the
  product, and the server is the part that can be missing.
- **The user is under stress at 3 a.m.** The design rules (no neon, one clear answer per
  screen, the source and the time of the last update always visible) are not decoration; they
  are the difference between a useful app and one that is ignored.
- **Small, explainable estimators can beat big ones on device.** The personalization model is
  a Bayesian update with four parameters and it is accurate enough to be useful, while it
  stays auditable and works offline.

## What's next

- Finish and publish the metrics of the three on-device models, then connect them to the
  native build.
- Parse the remaining image-only regions and extend automatic coverage, region by region,
  keeping the coverage table honest.
- Add a family mode: one shared set of devices for an apartment.
- Detect a local outage from the charging behaviour of several users in the same queue, with
  consent, as a hint rather than a fact.
- Ship signed Android and iOS builds and host the web app publicly.

---

## Built with

TypeScript, React Native, Expo, expo-router, Zustand, TanStack Query, expo-sqlite,
expo-notifications, ONNX Runtime, Python, FastAPI, SQLite, APScheduler, PyTorch, scikit-learn,
OpenCV, Hugging Face datasets, Wikimedia Commons API, Docker, Hugging Face Spaces.

## Links to fill in before submitting

- Repository: `<REPOSITORY_URL>`
- Demo video (2-3 minutes): `<VIDEO_URL>`
- Live web demo: `<DEMO_URL>`
- Android APK: `<APK_URL>`
