# D3 schedule images: sources, robots.txt, pairing, layouts

Collected 2026-12-02/03 (Kyiv time) by a helper of the `data` agent (claude-d7n4) for `ml/DATA_CONTRACT.md` D3.
Images: `data/schedule_images/raw/<provider>/<provider>_<YYYYMMDD>_<n>.<ext>` with a sidecar `<same stem>.json`
(source_url, page_url, fetched_at, published_at, schedule_date, sha256, width, height and source-specific fields).
Labels: `ml/datasets/schedule_images/annotations/<image stem>.json`. Manifest: `ml/datasets/schedule_images/manifest.csv`.
Scripts: `ml/datasets/schedule_images/scripts/` (stdlib only; `run_all.sh` rebuilds everything with the exact
parameters used, almost entirely from the on-disk cache).

## Web etiquette actually applied

- User-Agent `SvitloPlanerData/0.1 (student hackathon project, dataset research)` on every request.
- `robots.txt` of every host fetched first and obeyed (`_polite.py`; Google semantics with `*` and `$`; 401/403 or
  an unreachable host count as "disallow all"). Copies: `data/_cache/schedule_images/_robots/`.
- At most 1 request per 3 s per host (also across processes), every response cached in
  `data/_cache/schedule_images/<host>/`, a cached URL is never requested again. No login, no captcha or protection
  bypass, no address, account or EIC lookups, no form submissions.
- About 725 HTTP requests in total (707 cached responses + 16 robots.txt + a few re-fetches of option endpoints)
  plus one partial `git clone` (commits and trees only, no file contents, ~116 MB). Cache ~246 MB, images 69 MB.

## Result (manifest.csv, 302 images, 138 with paired labels)

| class (provider) | region | images | labeled | schedule dates | layout family |
|---|---|---|---|---|---|
| volynoblenergo | volyn | 45 | 0 | 2025-11-02 .. 2026-12-03 (37 days) | 2 stacked half-day grids, 30 min, 2 colours |
| loe-lviv | lviv | 80 | 80 | 2025-10-30 .. 2026-12-03 (34 days) | 12 text cards (desktop 6x2, mobile 2x6) |
| zakarpattiaoblenergo | zakarpattia | 31 | 0 | 2026-02-09 .. 2026-12-03 (21 days, dates by rule) | one wide 48-column grid, queue colours |
| sumyoblenergo | sumy | 30 | 0 | 2026-11-04 .. 2026-12-03 (30 days) | table of range chips on dark background |
| chernihivoblenergo | chernihiv | 30 | 0 | 2026-11-05 .. 2026-12-03 (29 days) | 12 text cards 4x3 (Telegram, 471x800) |
| khmelnytskoblenergo | khmelnytskyi | 25 | 0 | 2026-03-09 .. 2026-10-17 (19 days) | hourly grid + duration columns |
| dtek-kyiv | kyiv-city | 18 | 18 | 2026-10-01 .. 2026-11-30 (11 days) | repo template grid, 60/66 rows |
| dtek-kyiv-oblast | kyiv-oblast | 20 | 19 | 2026-10-02 .. 2026-12-01 (11 days) | repo template grid, 12 rows |
| dtek-dnipropetrovsk | dnipropetrovsk | 11 | 10 | 2026-10-03 .. 2026-12-02 (7 days) | repo template grid, 12/24/36 rows |
| dtek-odesa | odesa | 12 | 11 | 2026-10-04 .. 2026-12-03 (7 days) | repo template grid, 12 rows |

Splits (sha1(group) mod 100, group = provider_date): train 207, val 38, test 57. The 3 unlabeled DTEK images
are the "no data for this date" box, kept as negative examples (`content=no-data` in notes).
No label contains "maybe": DTEK fact data had none in the sampled days and the Lviv text has no such state.

## robots.txt per host

| host | result | used for |
|---|---|---|
| api-voe-poweron.inneti.net | 200: only a Cloudflare "content signals" preamble, no `User-agent`/`Disallow` lines and no actual signal -> no restriction | Volyn archive + images |
| voe-poweron.inneti.net | 200: `User-agent: *` / `Disallow:` (empty) -> allowed | 2 requests (SPA shell + JS, to find the API) |
| www.voe.com.ua | 200 (Drupal default rules) | robots only, no pages requested |
| api.loe.lviv.ua | 404 -> no restriction | Lviv archive + images |
| api-outage-zakarpat-energy.inneti.net | 200: Cloudflare preamble only -> no restriction | Zakarpattia media list + images |
| outage.zakarpat.energy | 200: `Disallow:` empty -> allowed | 2 requests (SPA shell + JS, to find the API) |
| zakarpat.energy | 200: `User-agent: *` `Allow: /`, BUT a group of ~260 named bots (incl. ClaudeBot, ChatGPT, PerplexityBot, CCBot) gets `Disallow: /`; our token `SvitloPlanerData` is not listed | 2 requests (home, schedule page) for discovery, then stopped on purpose; nothing downloaded from this host |
| www.soe.com.ua | 200: `Allow: /`, `Disallow: /admin/`, `Disallow: /api/` | only `/press-service/news?page=N` and `/uploads/public/news/*.png` |
| hoe.com.ua | 404 -> no restriction | news list, posts, `/Content/Uploads/...` |
| t.me | 404 -> no restriction | `t.me/s/chernigivoblenergo` (public preview) |
| cdn4.telesco.pe | 404 -> no restriction | Telegram photo files |
| github.com | 200: wildcard rules for `/*/tree/`, `/*/raw/`, `*/.git/`, `/*.git$`, `/*/*/commits/` etc.; the git smart-HTTP endpoints `<repo>.git/info/refs`, `<repo>.git/git-upload-pack` are not matched | one `git clone --filter=blob:none --no-checkout --shallow-since=2026-09-25` |
| raw.githubusercontent.com | 404 -> no restriction | JSON + PNG at fixed commits |
| api.github.com | 404 -> no restriction | 2 requests (repo metadata, tree listing) |
| energy.cn.ua, www.energy.cn.ua | unreachable (connect timeout) -> treated as disallow all | nothing |

## Per source

Counts below are the final set (see manifest); "labels" = paired ground truth written to `annotations/`.

### 1. Volynoblenergo (`volynoblenergo`, region `volyn`)

- Endpoint: `https://api-voe-poweron.inneti.net/api/archive_gpv_graphs?page=N&dateGraph[after]=YYYY-MM-DD`
  (API Platform / hydra, 30 per page, 739 items in total on 2026-12-02, back to 2025-11; ~5-12 versions per day
  while GPV is applied). Image = `https://api-voe-poweron.inneti.net` + `imageUrl.contentUrl` (desktop and mobile
  point to the same file). `dateGraph` is the schedule date. `dateCreate` is Kyiv wall time mislabelled `+00:00`;
  `uploadTimestamp` is real UTC.
- Machine-readable twin: none found. The API entrypoint (`/api/index.jsonld`) lists `actual_gpv_graphs`,
  `blog_gpvs`, `city_gpvs`, `street_gpvs` - all empty; `/api/docs` is 404. The official site's per-address forms
  are POST forms (not used). -> no paired labels.
- Selection: since 2026-10-01 every schedule date (last version, plus the first version on every 3rd date);
  older archive (2025-11 .. 2026-07) every 7th date.
- Layout (1750x2250 PNG, one 1920x2250 variant): portrait; title "ГПВ на DD.MM.YYYY" top left, "Інформація
  станом на HH:MM DD.MM.YYYY" under it, logo top left, top-right summary table "Загальна тривалість відключень з
  01.10.2026" (hours per sub-queue). Two stacked grids "00:00 - 12:00" and "12:00 - 24:00"; each has columns
  "Черга" (1..6, merged cells) and "Підчерга" (1, 2) and 24 half-hour columns labelled "00:00-00:30".
  Queues in ROWS: 12 rows (1.1 .. 6.2) per grid. Slot 30 min, one cell per slot (no split cells).
  Colors: light grey-blue = power on ("НАЯВНЕ ЕЛЕКТРОПОСТАЧАННЯ"), dark blue = off ("ВІДСУТНЄ"); no "maybe".
  Legend at the bottom. Very regular grid with white gaps: easiest target for an automatic cell annotator.

### 2. Lvivoblenergo (`loe-lviv`, region `lviv`) - extra source, not in the contract list

- Endpoint: `https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic` (one 2.2 MB JSON). Menu item "Arhiv"
  has 811 versions ("Графік передано HH:MM DD.MM.YYYY"), 603 of them (from 2025-10-30) carry `rawHtml` /
  `rawMobileHtml` = the same schedule as text, plus `imageUrl` (desktop PNG) and `slug` (mobile PNG).
  Files: `https://api.loe.lviv.ua/media/<name>.png`. (Same "poweron" platform as Volyn/Zakarpattia; the Zakarpattia
  frontend code also references `api.loe.lviv.ua`.)
- Paired ground truth: YES. `pair_labels_loe.py` parses "Група 1.1. Електроенергії немає з 08:00 до 11:30, з
  ..." / "Група 1.1. Електроенергія є." into on/off cells. Checks: text date == file date; transfer date is the
  schedule date or the day before; exactly 12 sub-queues; every line understood; no empty or backwards range
  (the archive contains a test item "на 12.08.2024" with "з 00:00 до 00:00" everywhere - rejected by these
  rules, and it is outside the selected dates anyway). `label_source`:
  `paired-json:https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic#menu_items/<id>`.
  Checked by eye: 3 images (03.12.2026 desktop + mobile, 13.01.2026 desktop) - text and image identical.
- Selection: since 2026-10-01 every date (last version + first version if its text differs + mobile image on every
  3rd date); 2025-10 .. 2026-09 every 5th date (mobile on every 2nd of those).
- Layout: not a grid. Desktop 2600 x (768..1076) px: 12 cards in 2 rows x 6; mobile 1080 x (1423..2440) px:
  12 cards in 6 rows x 2. Title "ГРАФІК ПОГОДИННИХ ВІДКЛЮЧЕНЬ", date in an orange box "DD.MM.YYYY" (top left on
  desktop, centred on mobile), LOE logo, footer "Інформація станом на HH:MM DD.MM.YYYY". Card: orange badge
  with the sub-queue ("1.1"), grey text "Електроенергії немає", then 1-5 lines "з HH:MM по HH:MM" (or
  "Електроенергія є"). Times on a 30-minute grid (labels use slot 30). Image height grows with the number of lines.
  Needs OCR of the time ranges, not cell colour classification.

### 3. Zakarpattiaoblenergo (`zakarpattiaoblenergo`, region `zakarpattia`)

- Endpoints: `https://api-outage-zakarpat-energy.inneti.net/api/options?option_key=pw_gpv_image_today|_tomorrow`
  (current two only) and `.../api/media_objects?page=N` (all 204 uploaded media, 197 of them `*_GPV.png`, back to
  2025). No archive with schedule dates on this instance; `blog_gpvs`, `city_gpvs` exist but are empty.
- Schedule date: printed only in the image title. File names use a rule on the upload time
  (`uploadTimestamp` in Kyiv >= 16:00 -> next day, else same day), checked by eye on two images only
  (`date_basis=upload_time_rule` in the sidecar) - may be off by one day for some files.
- Paired labels: none.
- Selection: all GPV uploads since 2026-09-01 + every 8th older upload, max 32.
- Layout (2020x530 PNG, landscape): one wide grid; title row "Прогнозовані години включення/відключення
  електроенергії на DD.MM.YYYY р." above the time header; columns "Черга ГПВ" (1..6, merged) and "Підчерга ГПВ"
  ("1-1" .. "6-2"; written with a hyphen) then 48 half-hour columns with vertical labels "00:00", "00:30", ...
  Queues in ROWS, 12 rows, slot 30 min. Off cells are filled with the queue's own colour (1 yellow, 2 green,
  3 orange, 4 light blue, 5 dark orange, 6 purple; the row header has the same colour); on = white. No legend,
  no "maybe".

### 4. Sumyoblenergo (`sumyoblenergo`, region `sumy`)

- Endpoint: `https://www.soe.com.ua/press-service/news?page=N` (Next.js; post list incl. HTML content is in the
  RSC payload `self.__next_f.push`). Posts of category "ГПВ"; field `date` = schedule date; image
  `https://www.soe.com.ua/uploads/public/news/<hash>.png` inside the post HTML.
- Paired labels: none. Post text has no hours. The site's schedule JSON `/next-api/shutdowns/schedules` is closed
  to third-party clients (403, encrypted per backend research) - not touched. `/api/` is disallowed by robots.
- Selection: newest 30 schedule dates since 2026-10-01, the image(s) of the last post per date.
- Layout (portrait, width 780/1052/1324/1596/1868 px depending on the max number of ranges in a row, height
  1824-1862): dark blue "tech" background, white logo and title "ГПВ на DD.MM.YYYY" top left; table with columns
  "Підчерга" and "Діапазони відключень"; 12 rows 1.1 .. 6.2 (queues in ROWS); each off range is a rounded chip
  "HH:MM - HH:MM" with the duration "N год. MM хв." below; chips alternate light grey / light yellow by row; an
  empty row shows "-". Not a time grid: needs OCR of the ranges ("22:00 - 00:00" = until midnight).

### 5. Chernihivoblenergo (`chernihivoblenergo`, region `chernihiv`)

- Website `chernihivoblenergo.com.ua` / `energy.cn.ua` not reachable from this network (timeouts; backend saw TLS
  errors). Used the official Telegram channel `@chernigivoblenergo` (44.3K subscribers, channel description and
  posts link to the official bot/site) via the public preview `https://t.me/s/chernigivoblenergo?before=<id>`.
  Photos from `cdn4.telesco.pe` (signed URLs that expire; `page_url` = `https://t.me/chernigivoblenergo/<id>` is the
  stable reference). The preview gives reduced images: 471x800 JPEG.
- Schedule date from the post text ("3 грудня в області діятиме Графік ..."). One post said "на 20 і 21 листопада":
  the parser takes the second date.
- "Change" posts mostly reuse one decorative banner (light bulb + "ГРАФІК ПОГОДИННИХ ВІДКЛЮЧЕНЬ", 800x420): a
  picture whose bytes appear in two different posts is treated as decoration and removed
  (`data/_cache/schedule_images/chernihiv_decorative_sha256.txt`). "Зміни значні" posts do carry a new schedule.
- Paired labels: none (post text has only the date and occasionally one changed range).
- Layout (471x800 JPEG, portrait): header with logo "ЧЕРНІГІВ ОБЛЕНЕРГО", title "ГРАФІК ПОГОДИННИХ ВІДКЛЮЧЕНЬ"
  and the date "DD.MM.YYYY" (sometimes "ОНОВЛЕНИЙ"), a blue warning paragraph; then 12 peach cards in 4 rows x 3
  (1.1, 1.2, 2.1 / 2.2, 3.1, 3.2 / ...), each with the sub-queue number and 1-3 lines "lightning icon HH:MM -
  HH:MM". Off ranges as text, 30-minute steps; needs OCR. Small text at this resolution.

### 6. Khmelnytskoblenergo (`khmelnytskoblenergo`, region `khmelnytskyi`)

- Endpoint: `https://hoe.com.ua/post/novini-kompaniji?p=N` and the linked posts.
- Finding: since late November 2026 the GPV posts are TEXT ONLY ("Підчерга 1.1 – 08:00-12:00; 15:00-18:00 ...",
  og:image is a stock photo of a light switch). Schedule images are in the post body only in older posts
  (2026-03 .. 2026-10). The text and the image are never in the same post in what was checked, so no paired
  labels (the script would keep such text in `paired_text` if it appeared).
- Only posts whose slug names one date ("...-na-17-zhovtnja.html") are used; FAQ/infographic posts were excluded
  after a first run picked up 5 explainer pictures. Schedule date = slug date (image alts are unreliable: "ГПВ-02042026"
  in the post for 3 April, "17102027" for 17.10.2026).
- Layout (1920x1126 / 1920x1079 / 1920x1064 / 1920x1021 / 1096x643 PNG, one 1280x750 JPEG): white background,
  title "Графік погодинних відключень на DD.MM.YYYY" top left (underlined date in the spring variant); table with
  the queue columns ("Черга/підчерга" with "1" + "1.1." in spring; "Черга" + "Підчерга" "1.1" in October), 24
  HOURLY columns "00:00 – 01:00" ... "23:00 – 24:00", then "Прогнозована тривалість відключень за добу, год" and
  "Частка відключених годин у черзі з початку місяця" columns. Queues in ROWS, 12 rows, slot 60 min (no split
  cells seen in the files viewed). Legend: light blue = "Електроенергія відсутня", white = "Електроенергія
  розподіляється"; the October variant adds grey = "Електроенергія може бути відсутня" (maybe). Footer
  "Опубліковано DD.MM.YYYY" and a sentence about the reason for the restrictions.

### 7. DTEK regions via `uapowerguardkit/outage-data-ua` (`dtek-kyiv`, `dtek-kyiv-oblast`, `dtek-dnipropetrovsk`, `dtek-odesa`)

- License: MIT (`LICENSE`: "Copyright (c) 2025 Alexander Tartmin"); DISCLAIMER: MIT covers the project's own
  material (code, templates, rendered visualisations); the primary outage data belongs to the operators.
- IMPORTANT: these PNGs are NOT official DTEK artwork. The repo's CI fetches DTEK pages (headless browser),
  writes `data/<region>.json` and renders `images/<region>/gpv-*.png` from that JSON with its own HTML template
  (Playwright + pngquant). The workflow `.github/workflows/scheduled.yml` commits JSON and images in ONE commit.
- Pairing: `fetch_dtek_repo.py` uses only commits that changed BOTH `data/<region>.json` and the image versus the
  parent commit (from the local partial clone, trees only), then downloads both files at that commit from
  raw.githubusercontent.com. `pair_labels_dtek.py` converts `fact.data[<00:00 Kyiv epoch>]["GPV<q>"][1..24]`
  (yes/no/first/second/maybe/mfirst/msecond -> two 30-min cells each). Checks: `fact.today` matches today/tomorrow
  image; all 24 hour codes known; image height must equal 338 + 57 x rows (template geometry measured on
  12/24/36/60/66-row images) where rows follow the template's own rule (read from
  `templates/html/schedule-shared.js`, function `buildGroups`: union of `preset.data` and the day's fact groups,
  sorted numerically; groups without fact data are drawn as "Дані графіка відсутні" and listed in `no_data_rows`).
  Images rendered before ~2026-10-30 used an older template (only fact groups, header "Черга") - accepted only when
  the row count matches (`row_rule` field in the label). `label_source`:
  `paired-json:uapowerguardkit/outage-data-ua@<commit>`. Checked by eye: 3 images (kyiv-oblast 02.12, kyiv 07.10
  old template, kyiv 30.11 new template) - rows and half-hour cells match the labels.
- Selection: 2026-10-01 .. 2026-12-02, one date every 6 days per region (offset per region),
  `gpv-all-today.png` (last paired commit before 12:00 Kyiv) and `gpv-all-tomorrow.png` (last paired commit before
  23:00 the day before); at most 1 "Помилка: відсутні дані на обрану дату" image (1325x395) per region kept as a
  negative example. A tomorrow image whose JSON has no data for tomorrow is skipped: the old template then drew
  TODAY under the tomorrow file name (seen on 2026-10-27 Dnipro and 2026-10-01 Kyiv). Per-queue images
  (`gpv-<q>.png`, `-week`, `-summary`, `-emergency`) not used: they mix today, tomorrow and the weekly preset in one
  picture, which the single-date D3 label cannot express.
- Layout (1325 px wide, height 338 + 57 x rows: 1022 for 12 rows, 1706/2390 for Dnipro 24/36 rows, 3758/4100 for
  Kyiv 60/66 rows): light background; title "Графік відключень на <d> <month> по всіх групах (<region>)"; grey line
  "Оновлення розкладу в джерелі: ... · Дані отримано: ..." (older: "Дата та час останнього оновлення ..."); table
  with a split corner "Час / Група", 24 hourly columns with vertical labels "00-01" .. "23-24"; queues in ROWS
  ("Група 1.1" ..., Dnipro also "ЦЕК 1.1" ...). Cell: white = on; grey with a black crossed-lightning icon = off;
  half grey + yellow-black icon = off in the first or second 30 minutes ("Перші 30 хв." / "Другі 30 хв.");
  "maybe" uses a lighter grey icon (week template). Legend at the bottom.

## Other oblenergos that publish schedules as images (not collected here)

- Zhytomyroblenergo: same poweron platform (`api-ztoe-poweron.inneti.net`, option `pw_gpv_image_today`), image
  stale since 2026-11-13 (backend research), so skipped.
- Chernivtsioblenergo: `@oe_cv_ua` posts text AND images; the website `oblenergo.cv.ua/shutdowns/` has an HTML
  half-hour grid (backend parser `chernivtsi_cv.py`). Best next candidate for paired labels (same post or same
  time). Not collected.
- Kirovohrad (`t.me/s/SvitloKropyvnytskyiMisto`, text + image, official status not checked), DTEK Odesa posts in
  `@dtek_ua` ("Одещина: графіки відключень на <дата>" with an image), Ternopil (`@ternopiloblenerho`, image is
  decorative only).

## Not done / caveats

- Images are stored at original size (long side up to 4100 px). The contract wants long side <= 1024 px when
  saving; resizing and pHash near-duplicate removal need Pillow (not used: stdlib-only rule). Exact duplicates
  are removed by sha256.
- `table_bbox` is `null` in all labels.
- Unlabelled sources (Volyn, Zakarpattia, Sumy, Chernihiv, Khmelnytskyi) still need an annotator: Volyn,
  Zakarpattia and Khmelnytskyi are colour grids (pixel sampling will do); Lviv, Sumy, Chernihiv are text ranges
  (OCR, but Lviv already has exact labels).
- Zakarpattia file dates come from an upload-time rule, not from the image (see above).
- Chernihiv images are the reduced Telegram preview (471x800).
- The DTEK images are a repo template, not official artwork; the label is exact for what the template drew from
  that JSON, but the template's look is only one design.
- Splits are by `group = provider_date`; versions of one day stay together, but neighbouring days of the same
  provider can land in different splits.

## Правило про агентов Claude (2026-12-03 00:32, claude-d7n4)

robots.txt zakarpat.energy запрещает сайт для ClaudeBot, Claude-User и Claude-SearchBot. Сборщик - агент на Claude, поэтому такой отказ соблюдаем: кэш двух разведочных запросов к zakarpat.energy удалён, данные оттуда не используются. Картинки графиков Закарпаття взяты с других хостов: outage.zakarpat.energy (robots.txt разрешает всех: пустой Disallow) и api-outage-zakarpat-energy.inneti.net (правил нет), поэтому остаются в датасете.

С этого момента `scripts/_polite.py` пропускает URL, только если robots.txt разрешает его и для нашего токена, и для токенов ClaudeBot и Claude-User. github.com разрешает агентов Claude (Crawl-delay 1), клон репозитория допустим.

## D-013: зеркало ДТЕК исключено (2026-12-03 00:58, claude-d7n4)

По решению D-013 (DECISIONS.md) данные зеркала uapowerguardkit/outage-data-ua не используем: по README зеркала оно получает данные ДТЕК браузером, который проходит защиту от ботов. Удалены 61 картинка (dtek-kyiv, dtek-kyiv-oblast, dtek-dnipropetrovsk, dtek-odesa), 58 разметок, частичный клон репозитория и кэш raw.githubusercontent.com / api.github.com. Скрипты fetch_dtek_repo.py и pair_labels_dtek.py помечены как отключённые и не запускаются из run_all.sh. Київщина, Одещина и Дніпро (ДТЕК) в D3 сейчас не представлены; официальные картинки ДТЕК из их Telegram-каналов можно добавить, если robots.txt и правила это позволят.
