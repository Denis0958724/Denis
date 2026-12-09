# Svitlo-Planer - Arbiter Hacks V1

**Track:** General Track
**Repository:** https://github.com/Denis0958724/Denis
**Demo video:** https://youtu.be/KNfNNrCvOHk
**Live demo:** https://svitlo-planer.pages.dev/?demo=1&lang=en
**Android build:** `https://drive.google.com/file/d/1qVS2AenKNjfigIdFhZX0a2-yUlbju4y-/view?usp=sharing` (same file on Expo: `https://expo.dev/artifacts/eas/Hv7-5_KJQh784RQZfBMjDK2qj--AuIyE-tteQ5W9KL0.apk`)
**API server:** https://svitlo-planer.onrender.com/docs (interactive API docs; health check
`/v1/health`; free hosting plan: the server sleeps after 15 minutes without requests, so the
first request after a pause can take up to about a minute)

The video placeholder above is filled in by the project owner when the recording is ready. The
Android build link above is a real EAS artifact (versionCode 4, built 2026-12-08 from the same code as the post-redesign
v3), not a placeholder.
Everything below is written from the state of the repository.

---

## Inspiration

Ukraine runs rolling hourly blackout schedules. The schedule for a given queue is published in
advance and then rewritten during the same day: on 2 December the Kyiv source switched from
emergency outages (23:27) back to a published schedule (23:42); the 23:42 response is kept as a
test fixture. A person with a power station, a
power bank, a router and a laptop has to answer three questions every morning: what can I charge
right now, how long will each device last without mains power, and what do I do when the schedule
changes while I am asleep.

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
  crawlable official source and stay manual; Crimea is marked unavailable; the full table for
  all 26 regions is in [docs/COVERAGE.md](https://github.com/Denis0958724/Denis/blob/main/docs/COVERAGE.md). For manual and image-only regions (or when offline),
  a 24-hour manual schedule editor lets the user enter outage hours locally, clearly labelled
  as hand-entered so it is never confused with an operator source.
- **Change detection.** Every published version is hashed over its content, so a rewritten
  schedule produces a new version, a diff summary and a push notification. The history of
  versions is kept, which is what lets the app show "changed at 23:42" with the old window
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
- **Photo recognition.** In the browser build, the shipped ONNX models run locally: `device_type.onnx`
  recognises a device's type, and `charge_led.onnx` and `digits.onnx` read a charge level from an LED
  bar, a digital display or a battery screenshot. Nothing is uploaded on its own; if the user wants a
  second opinion, an explicit "Recognize on the server" button sends that single photo to our own
  backend. A photo of a published schedule table goes the same way: in the Schedule tab the user
  picks it after a one-line consent, our server parses it (`schedule_image_parser`), the app shows
  the windows of the user's own queue with the lowest cell confidence, and only after they confirm
  is it saved as a day marked "from photo". Offline the button says that recognition needs the
  server.
- **Offline by design.** The last schedule, manual schedules, the devices, the plan and the
  local notifications are stored on the device and keep working when the network is gone,
  which is exactly when they matter most. No account is required: there are no phone numbers,
  no ads and no third-party analytics. An optional Google sign-in (Firebase Auth + Cloud
  Firestore) can sync the device list, queue and settings across the user's own devices;
  everything still works without it.

## How we built it

### One codebase for web, Android and iOS

The client is Expo (React Native 0.88, SDK 58) with TypeScript and expo-router, so the web
(PWA), Android and iOS builds come from the same source. State is Zustand, server data is
TanStack Query with an offline-first policy, and client persistence uses a key-value layer
backed by `localStorage` on the web and local device storage on native (schedules, devices,
charge history, manual days and preferences stay on the device). Notifications are
expo-notifications (local on mobile, scheduled from the cached schedule) plus Expo Push and
Web Push with VAPID for schedule changes. The demo server has its VAPID keys and accepts
subscriptions from the web app, but delivery of a real notification is not verified end to end
yet, and on the free hosting plan it is not reliable: an idle server sleeps and does not poll the
sources meanwhile, and its disk is temporary, so subscriptions are lost when it restarts. On-device ML inference runs through
`onnxruntime-web` (WASM) in the browser. On native builds the `onnxruntime-react-native` runtime
is still a stub, because it needs an EAS development build that we have not produced yet, so
they fall back to manual input or an explicit "Recognize on the server" button. The server path
never runs automatically: a photo leaves the
device only when the user taps that button, is processed in request memory, and is never
written to disk or to logs.

### The backend

FastAPI with SQLite and APScheduler. Each official source has its own parser in
`server/parsers/`, all registered in one place and all backed by a saved fixture and tests.
The HTTP client is deliberately polite: it sends an honest User-Agent, respects `robots.txt`
per RFC 9309, pauses at least five seconds per host, caches responses and never bypasses a
bot challenge. We do not use third-party mirrors of DTEK data because that data is obtained by
circumventing the utility's protection.

The API is a small versioned surface (`/v1/regions`, `/v1/schedule`, `/v1/schedule/history`,
`/v1/outage/status`, `/v1/outage/report`, `/v1/address/*`, `/v1/push/*`, `/v1/catalog/devices`,
`/v1/infer/*`), described in [docs/CONTRACTS.md](https://github.com/Denis0958724/Denis/blob/main/docs/CONTRACTS.md) and exported in
`server/openapi.json`. The Docker image stays lean by default (pure-Python Model 4 only) and
supports `--build-arg INSTALL_INFER=1` to bundle the optional ONNX server inference stack.

### The charging planner

The planner is a deterministic, rule-based algorithm written in pure TypeScript
([app/src/planner/](https://github.com/Denis0958724/Denis/tree/main/app/src/planner), specification in [docs/PLANNER.md](https://github.com/Denis0958724/Denis/blob/main/docs/PLANNER.md)). It works on the next 24-48 hours of outage windows, sorts loads by priority
(connectivity first, then light, then work and study), and greedily assigns charge windows
while respecting the socket power limit, discharge efficiencies (such as 0.85 for stations and
UPS units), and power chains. Every action carries a reason key that the UI renders in one
line ("because the outage starts at 12:00"). It is covered by 249+ planner tests, including
table-driven cases built from real schedules of four utilities.

Three modes govern the behaviour: `normal` when an active schedule applies, `economy` when no
schedule is available or the schedule is suspended/mismatched (waiting, emergency status
without confirmed power loss, power on against schedule, or high unplanned-outage risk while
mains power is on), and `emergency` when a confirmed unplanned outage of unknown duration is
active, shedding priority 3-4 loads whenever needed so priority 1-2 loads (connectivity and
light) survive.

### The models

Five models, each with its own model card in [docs/models/](https://github.com/Denis0958724/Denis/tree/main/docs/models); the data the other four
learn from is described in [docs/datasets/](https://github.com/Denis0958724/Denis/tree/main/docs/datasets) and in the README files under
`ml/datasets/` (`personal_energy` learns only from the user's own readings). All five are
measured; Model 3 (schedule photos) runs on the server and reaches its 97 % cell target on the
held-out test split (with the caveats below); its one clean measurement on fresh images, taken before
the last two fixes, was 84.3 %. The numbers below are only the ones we actually measured.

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

**Model 5 - `personal_energy` (on device, no training).** A Bayesian estimator running locally: from the user's own measurements ("80 % to 35 % in five hours with the router") it
estimates how long the device really lasts and how fast it really charges, and reports its own
uncertainty. The prior is the device catalog, the posterior is updated in log space with
Cauchy reweighting so one wrong reading cannot move the estimate, and every measurement loses
half of its weight every 120 days. It runs offline and the measurements never leave the phone.

On 400 simulated users with a fixed seed, the median relative error of the runtime forecast
falls as measurements accumulate:

| Measurements | Median error | 90th percentile |
|---:|---:|---:|
| 0 (catalog only) | 32.9 % | 76.8 % |
| 1 | 13.2 % | 48.6 % |
| 3 | 6.5 % | 21.0 % |
| 12 | 2.8 % | 7.0 % |

This is a simulation, not real batteries; the assumptions (log-normal spread, constant load)
are written down in [docs/models/personal_energy.md](https://github.com/Denis0958724/Denis/blob/main/docs/models/personal_energy.md).

**Model 2 - `charge_reader` (on device, two ONNX models).** Reading a charge level from a photo
has three different failure modes, so it is two small models with one shared contract: a
MobileNetV3-Small with two heads (`charge_led.onnx`, 7.27 MB FP32) counts the lit segments of
an LED bar and the total number of segments, and a convolutional CRNN with CTC
(`digits.onnx`, 2.52 MB INT8) reads the percentage on a seven-segment display or on a battery
screenshot. Both run on the device; the server fallback is only reachable after an explicit
user action (see Privacy).

Training used only synthetic renders (60 000 LED strips and 140 000 display frames generated
programmatically): no real photo entered the training, the real photos were only used for
evaluation.

| Model | Real test set | Result | Classical baseline |
|---|---|---|---|
| `charge_led`, exact lit segments | 13 real LED bars | **13/13 (1.0000)** | 10/13 (0.7692) |
| `charge_led`, all unique real bars (lit = 0, 2, 3, 4, 5) | 18 photos | **17/18 (0.9444)** exact, 18/18 within one segment | 12/18 (0.6667) |
| `digits`, real single-line displays | 3 photos | 2/3 exact sequences, **0.9000** character accuracy | - |
| `digits`, real seven-segment displays | 55 photos | **0.8000** character accuracy | - |

On synthetic validation the LED model reaches 0.9440 exact and 0.9833 within one segment, and
the display model reaches 0.9850 exact sequences on displays. Median CPU inference latency is
9.92 ms per frame for `charge_led.onnx` and 119.4 ms per frame for `digits.onnx`. To protect
the charging plan against hard negatives (cluttered multi-block power-station panels or plain
dark/blank frames that trigger `0/4` LEDs at high confidence), automatic saving for existing
devices is gated by calibrated guards synced between Python and the app: `confidence >= 0.90`
with `lit >= 1` for LEDs, and `confidence >= 0.95` with `percent >= 10` for digital displays;
anything else opens the prefilled confirmation sheet.

Two things we keep visible: the real test set is small (21 real LED photos in total - 14 in the
test split, 6 in train and 1 in validation - and 61 real display photos, of which only 6 are
displays of our own kind of device), and static INT8 quantization broke the LED model (0.9440 ->
0.4177), so it ships in FP32 at 7.27 MB, under the 15 MB limit.

**Model 1 - `device_type` (on device, ONNX).** Ten classes (power bank, power station, laptop,
smartphone, tablet, router, UPS, rechargeable lamp, 12 V battery, other), transfer learning from
a MobileNetV3-Large with the convolutional weights quantized to INT8 (4.4 MB, under the 15 MB
limit). Static activation quantization was rejected because it cost 6 to 18.5 points on
validation, far above the 1-2 point rule we set ourselves.

The shipped v3 checkpoint was trained on 1,546 open-licensed photos (only 11 charging stations
and 22 UPS units among them), plus 81 sharp frames from the participant's own device videos
(training only; his photos are never trained on). When rare classes were rebalanced later, 40 of
those training photos moved into validation and test, so we removed every file that any run had
trained on and re-measured on a clean test set of **314 real photos** the model never saw,
including 5 participant home photos: **top-1 0.752**, **top-3 0.933**, balanced accuracy 0.747 and
a calibration error of 0.121. The target of 0.90 top-1 is **not met**: rare classes are scarce in
openly licensed data, and adding 1,060 web images of unknown license to training only did not
help (0.713 against 0.732 top-1 for the open-licensed v1 baseline and 0.721 for the shipped v3
on the clean validation set), so the shipped model stayed on open-licensed photos plus the
participant's own training-only video frames. What the app does with uncertainty matters more than the headline score:
at the confidence threshold of 0.72 the model answers on 42 % of the photos and is right on
97 % of them (at 0.65 it would answer on 49 % and be right on 92 %), and below the threshold the
screen asks the user to choose from the three most likely types. With top-3 at 0.933 the right
type is almost always one tap away. The remaining confusions are honest ones: a black UPS box
looks like a router, a phone in a hand looks like a power bank.

**Model 3 - `schedule_image_parser` (runs on the server, measured, used by the photo import in the Schedule tab).**
Parsing a schedule table image into the same format the automatic parsers produce. The dataset of
240 real tables from 6 utilities is built and annotated. The classical part (OpenCV grid detection,
readers for utilities that publish one card or one row per queue, colour rules and a text fallback)
had its rules and thresholds chosen on the train and validation tables; the test tables were not
used to choose them, but we did score them after each improvement (see below). Queue names and hours
are read by a digit reader fine-tuned on synthetic table and card fonts (`digits_tables.onnx`, a
separate file, so the reader of device displays and its calibrated thresholds stay as they were). On
the 52 held-out test tables the server pipeline finds the table in every case and reads **98.7 % of
the cells** correctly, above our 97 % target on that split, and a whole queue is read without a single
mistake in 91.7 % of them; the first rule-based version read 61.6 % and 44.7 %. Treat the test number
as optimistic: we scored the test split after each of six improvements, and it has no Khmelnytskyi
tables. By utility (all 240 tables, train and validation included, in the mode the server runs -
classical parser first, the segmentation network below when it finds no table; 98.1 % of the cells
and 91.6 % of whole queues overall): Lviv 99.98 %, Sumy 99.2 %, Khmelnytskyi 98.9 %, Chernihiv
94.7 %, Zakarpattia 92.5 %, and Volyn 100 % - though for Volyn the ground truth is our own automatic
colour annotation, so 100 % means "the parser agrees with it", not an independent truth. What is
left are whole queues on the Chernihiv cards and Khmelnytskyi grids (68 % and 73 % read without a
mistake; one wrong cell out of 48 breaks a queue) and cell states in the Zakarpattia grid layout.

The pipeline also reads the date of the schedule from the picture. On the 188 training and validation
tables it is right on 86 and missing on 102 (Khmelnytskyi, Volyn and Zakarpattia go through the grid
parser, which does not read the date yet); a reading that is likely wrong - a misread year or a lost
digit of the day - is dropped rather than saved. On none of our sets is a wrong date saved without a
warning: when the date is missing, the app says so and asks whether the schedule is for today or
tomorrow.

After the tuning was finished we collected 30 more official images that were not in the dataset and
that nobody saw during development, and measured the pipeline on them once, with no changes (25
count; 5 are other versions of a day already in the training tables). It read **84.3 % of the
cells**. Almost the whole gap was Khmelnytskyi: 64.2 % on 10 grid tables, a layout the held-out test
split does not contain. Most of these labels were made with the same colour-and-grid method the
parser uses and checked by eye, so they measure agreement rather than independent accuracy; on the 7
images labelled independently (paired text for Lviv, read by eye for Sumy and Chernihiv) the
pipeline read 100 %, 100 % and 84 % of the cells. Looking at one failed Khmelnytskyi image showed
the cause - the grid detector lost four of the twelve sub-queue rows - and we fixed it, choosing the
fix on train and validation only, together with a lightning icon that the digit reader took for a
digit on Chernihiv cards. On the same fresh set the pipeline now reads 97.5 % of the cells
(Khmelnytskyi 97.0 %), but since a fresh image showed us the Khmelnytskyi problem, the set is no
longer untouched for that utility, so 84.3 % stays our only clean number on it. Because the set is small, treat the per-utility numbers as a rough guide.

The second learned part is a small segmentation network (TableUNet, 1.37 M parameters,
`table_seg.onnx`, INT8, 1.43 MB) trained only on synthetic tables. On 400 synthetic validation tables
it finds row boundaries with F1 0.90 and column boundaries with F1 0.89 and reads 98 % of the cell
states. On real photos it is strong on grid tables (Khmelnytskyi 81 % of cells against 62 % for the
classical parser on the train split) and fails on card layouts it never saw. We chose how to combine
it with the classical parser on the train and validation tables only: the classical parser first,
then the network when it finds no table. That raises cell accuracy from 88.8 % to 93.5 % on train
and validation, but on the 52 held-out test tables the result is exactly the same with and without
it, because the classical parser finds every test table and the network never runs. We report that as
it is: no gain from the network on the held-out test. The model card has every number by split and
provider.

### Datasets and licensing

We collect only what we are allowed to use, and every image or text has a manifest row with
its source URL, license, author, class, label and split.

- **D1 device type**: 2,172 reviewed photos (`ml/datasets/device_type/manifest.csv`): 2,167 with
  open licenses and 5 participant home test photos with EXIF stripped. The splits are 1,546 train,
  298 validation and 328 test across 10 classes; the sources are Open Images V7 (1,141, CC BY 2.0),
  Wikimedia Commons (783, CC0, CC BY, CC BY-SA, public domain), Flickr CC BY 2.0 via CommonCatalog
  on Hugging Face (153), GIZ e-waste (90, CC BY 4.0) and 5 participant photos - 14 open license
  variants in total. Duplicate removal uses sha256 and perceptual hash, face detection rejects
  frames with people, and splits are grouped by photographer or source (922 train, 195 validation,
  203 test groups) with no group in two splits. The 40 photos that moved between splits when rare
  classes were rebalanced were removed from the evaluation of the shipped model (see Model 1).
- **D2 charge indicators**: 21 real LED indicator photos (`ml/datasets/charge_led/manifest.csv`:
  20 open-licensed plus 1 participant home photo; 14 in test, 6 in train and 1 in validation - no
  real photo was used for fitting, both models were trained on synthetic renders only) and
  61 real display photos (`ml/datasets/charge_display/manifest.csv`: 55 MIT blood-pressure monitor
  seven-segment LCDs used solely as a digit-reading test benchmark, 4 open-licensed device
  displays and 2 participant home device displays; 60 in test and 1 in validation). Training uses
  programmatically generated synthetic renders, never scraped product photos.
- **D3 schedule images**: 240 real schedule tables published by 6 utilities (44, 31, 80, 30, 30
  and 25 tables), with cell-level annotations produced by color and grid analysis, by reading the
  intervals on the picture and by the operator's own paired text, and checked against overlays.
- **D4 outage messages**: 1,700 posts from 14 providers (13 regional utilities plus Ukrenergo),
  collected from 20 official Telegram channels and utility websites (1,196 Telegram posts and
  504 website posts) and split by time and by provider: 1,098 train, 204 validation and 398 test
  (the 136 newest posts of the known providers and 262 posts of three providers held out
  entirely, whose posts never appear in training or validation).

We do not use photos from marketplaces or vendor product pages in our open manifests. Labels
for D4 were produced by deterministic rules and assisted review, not by human annotators, and
a blind re-check of a 15 % sample found about 5.5 % type errors; that noise is part of the
measured numbers.

One training supplement has a weaker provenance and we state it plainly: to cover classes that
are rare in openly licensed sources (power stations, UPS units, 12 V batteries, rechargeable
lamps) we also collected 1,715 images from ordinary image search results whose license is
unknown; after deduplication against all validation/test splits and manual visual filtering,
1,060 clean images remain for training only (`T-068`). They are never used for validation or
testing and they are not redistributed (not in the repository, not in this submission, not in the
video). We trained a variant on them and it did not help (clean validation top-1 0.713 against
0.732 for the open-licensed v1 baseline and 0.721 for the shipped v3, and studio shots on a white
background taught it to call ordinary devices charging stations), so the shipped `device_type.onnx`
does not use them.

### Privacy

No account is required. Device data, charge history, manual schedules and personal
estimates stay locally on the user's device (`localStorage` on web, local key-value storage on
native). An optional Google sign-in (Firebase Auth + Cloud Firestore) syncs only the device
list, region/queue, language, theme and reminder lead time to the user's private document; the
street address, building ID, charge history, manual schedules and photos stay on the device.
Anonymous power-outage crowd reports use a random per-device pseudonym (no hardware
ID, no address), stay active locally for 3 hours, are purged on the server within 24 hours,
and are erased together with all local data by "Delete all data". The backend runs with HTTP
access logging disabled, so client IP addresses are never written to disk. Address lookup
uses POST JSON, and the query is never written to logs or databases. Photos are processed on
the device; the server-side recognition fallback only runs when the user explicitly taps
"Recognize on the server", the image is handled in memory and is not written to disk or to
logs, and the temporary photo is discarded when leaving the screen. The policy is in
[docs/PRIVACY.md](https://github.com/Denis0958724/Denis/blob/main/docs/PRIVACY.md).

### Tests

As of 2026-12-08: 312 backend tests (`pytest server/tests`, `ruff` clean) and 560 client tests
across 54 Jest suites, of which 249 cover the planner; a strict TypeScript configuration
(`tsc --noEmit` clean) and a clean ESLint run. The client suite also contains design-guard tests
that fail if the interface regresses to disallowed styling (pure white, shadows, the colored
left stripe) or banned text (long dashes, exclamation marks). Schedule parsers are tested against saved
fixtures, the planner against real schedules, i18n against forbidden terms and tone rules, and
the models against held-out test splits that are never used for tuning.

## Challenges we ran into

- **The official data is not uniform.** Every utility publishes differently: JSON for one,
  an RSS feed for another, a two-step list-and-detail API for a third, an HTML table for a
  fourth, and PNG images for a fifth. Several utilities have no crawlable source at all
  because they forbid crawlers in `robots.txt`, require a token-bearing form, or sit behind an
  anti-bot challenge. We decided not to work around any of those and instead keep those
  regions usable through manual queue selection and the offline 24-hour schedule editor,
  documented honestly in the coverage table.
- **Schedules change shape and status mid-day.** The same queue is published in several shapes, queues are
  renamed, a day can switch between "schedule published", "not published yet" and "emergency",
  and one utility publishes its photo tables as two grids of 12 hours that have to be joined into
  one day. Every parser ends up with its own edge cases, and the version hash had to include the
  day status, otherwise a switch from "waiting" to "emergency" produced no new version and no
  notification.
- **Three distinct charge-indicator formats.** Reading the charge level from a photo has three different
  failure modes: counting lit LED segments, reading digits on a seven-segment display, and
  reading a battery percentage from a screenshot. For the display mode we generate synthetic
  seven-segment renders and train a small CRNN, because there are almost no real examples.
- **A native ONNX runtime on Expo is not ready.** `onnxruntime-react-native` is a native module,
  so it only runs in an EAS development build, which we have not produced yet. The browser
  runtime and the server-side fallback carry the first release, and the native build follows.
- **Nobody can read the schedules from one screenshot.** The queue headers are text in
  different layouts, the hours are columns with different widths, and some utilities publish
  a table where the cell meaning is only in the fill color. We detect the grid geometrically
  and classify cells. The measured pipeline reads 98.7 % of the cells correctly on the held-out
  tables, above our 97 % target on that split (61.6 % for the first rule-based version); on 25
  fresh images measured once it read 84.3 %, and the fix for the Khmelnytskyi rows behind most of
  that gap came from studying those images; the trained segmenter helps only on grid tables
  the classical detector misses, and the held-out test has none of those.

## Accomplishments that we are proud of

- The whole schedule pipeline is honest about its limits: 26 regions are classified as
  automatic, photo-based, manual or unavailable, each with the reason, the date it was checked
  and the fixture that proves it.
- The planner is a pure function with a one-line reason for every action, and it still explains
  itself when the schedule changes under it.
- Offline operation was built into the core from day one: the schedule cache, the device list,
  the local notification scheduler and the planner all work with the network off,
  and the demo mode (`?demo=1`) can show exactly that state.
- Schedule version history is visible directly in the interface: the app shows what
  changed, when, and the previous window struck through once.
- Every model card documents known failure modes alongside the scores.

## What we learned

- **Data collection took more time than model tuning.** Reviewing licenses, deduplicating images
  and verifying labels mattered far more for accuracy than swapping training scripts.
- **Honest splits change what you can claim.** Splitting by source instead of at random turned
  a good-looking score into a much worse and much more useful one, because it showed exactly
  where the model breaks.
- **Offline is the primary operating mode.** When the network drops during a blackout,
  the cache, local notifications and local plan recalculation keep working without the server.
- **The user is under stress at 3 a.m.** High-contrast typography, sharp readable framing, one
  clear answer per screen, and visible source timestamps make the app usable in the dark.
- **Small, explainable estimators can beat big ones on device.** The personalization model is
  a Bayesian update over two per-device scale factors (capacity and charge rate) with their
  uncertainty, and it is accurate enough to be useful while staying auditable and working
  offline.

## What's next

- Finish Model 3 (`schedule_image_parser`): the card and row layouts and the table digit reader are
  done; what is left is whole queues on the Chernihiv cards and Khmelnytskyi grids and the cell
  states in the Zakarpattia grid layout, plus a new untouched set of fresh images to measure on. The photo import was checked in the web build at 360 and 1280 px,
  not yet on a phone.
- Collect more real photos of the rare classes (charging stations and UPS units) under open
  licenses, because that is what holds `device_type` below the 0.90 top-1 target.
- Connect `onnxruntime-react-native` to the native mobile builds in an EAS development build.
- Parse the remaining image-only regions and extend automatic coverage, region by region,
  keeping the coverage table honest.
- Add a family mode: one shared set of devices for an apartment.
- Detect a local outage from the charging behaviour of several users in the same queue, with
  consent, as a hint rather than a fact.
- Ship signed Android (Play Store) and iOS (App Store) releases alongside the live web app.

---

## Built with

TypeScript, React Native, Expo, expo-router, Zustand, TanStack Query, expo-sqlite,
expo-notifications, ONNX Runtime, Firebase (optional Auth and Cloud Firestore), Python, FastAPI,
SQLite, APScheduler, PyTorch, scikit-learn, OpenCV, Hugging Face datasets, Wikimedia Commons API,
Docker, Render (server hosting), Cloudflare Pages (web hosting).

## Links to fill in before submitting

- Repository: https://github.com/Denis0958724/Denis
- Demo video (2-3 minutes): https://youtu.be/KNfNNrCvOHk
- Live web demo: https://svitlo-planer.pages.dev/?demo=1&lang=en
- Android APK: `https://drive.google.com/file/d/1qVS2AenKNjfigIdFhZX0a2-yUlbju4y-/view?usp=sharing` (same file on Expo: `https://expo.dev/artifacts/eas/Hv7-5_KJQh784RQZfBMjDK2qj--AuIyE-tteQ5W9KL0.apk`)
