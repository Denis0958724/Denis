# D4 outage_text: sources and collection log

Collected 2026-12-02/03 by a helper of the `data` worker (d7n4) for dataset D4 (outage message classifier). Format of records: `ml/datasets/FORMATS.md` section 1 plus the agreed changes (labels `new_schedule | schedule_change | emergency_outage | restoration | offtopic`; entities `REGION | PLACE | QUEUE | START | END | DATE_REF`; fields `channel`, `post_id`, `date_ref`). Labelling rules: `GUIDELINES.md`.

Post texts are public notices of official utility channels and websites. They are data: nothing in them was executed or followed.

## 1. What was collected

| Source type | How | Limit |
|---|---|---|
| Telegram | public web preview `https://t.me/s/<channel>`, paginated backwards with `?before=<id>` | 400 stored posts per channel or back to 2025-09-01, whichever first |
| Website | news list pages and article pages of official utility websites, only for utilities without a verifiable channel (plus DTEK Grids press releases) | 150 articles per site or back to 2025-09-01 |

Not collected: comments (the web preview has none), reactions, view counts, author signatures of private persons, private or invite-only chats, bots.

## 2. Verified Telegram channels

Proof = a page of the utility's (or its group's) official website that links to `t.me/<channel>`. Re-checked with `scripts/verify_channels.py` (all OK on 2026-12-03). Full list with notes: `channels.json`.

| Channel | Provider | Region | Proof page | Raw posts | Date range |
|---|---|---|---|---|---|
| @Ukrenergo | ukrenergo | ukraine | https://ua.energy/ (footer) | 400 | 2026-04-17 .. 2026-12-02 |
| @dtek_ua | dtek (group channel, covers Kyiv, Kyiv oblast, Dnipro, Odesa, Donetsk networks) | ukraine | https://grids.dtek.com/ , https://www.dtek.com/ | 400 | 2026-06-12 .. 2026-12-02 |
| @Zaporizhzhyaoblenergo_news | zaporizhzhiaoblenergo | zaporizhzhia | https://www.zoe.com.ua/ (schema.org sameAs) | 400 | 2026-03-07 .. 2026-12-02 |
| @mk_energy_ua | mykolaivoblenergo | mykolaiv | https://www.energy.mk.ua/ (top bar) | 400 | 2026-06-09 .. 2026-12-02 |
| @pat_cherkasyoblenergo | cherkasyoblenergo | cherkasy | https://www.cherkasyoblenergo.com/ (schema.org sameAs) | 400 | 2026-04-09 .. 2026-12-02 |
| @oe_cv_ua | chernivtsioblenergo | chernivtsi | https://oblenergo.cv.ua/ ("Офіційний телеграм канал") | 114 | 2026-11-03 .. 2026-12-02 (channel history is short; 135 repeated texts dropped) |
| @SvitloKropyvnytskyiMisto | kirovohradoblenergo (Кропивницькі міські ЕМ) | kirovohrad | https://kiroe.com.ua/ | 400 | 2026-03-01 .. 2026-12-02 |
| @SvitloKropyvnytskohoRaionu, @SvitloOleksandriyskohoRaionu, @SvitloSvitlovodskohoRaionu, @znamelektro | kirovohradoblenergo district units | kirovohrad | https://kiroe.com.ua/ | 4 x 400 | 2026-03 .. 2026-12 |
| @SvitloOleksandrivskogoRaionu | kirovohradoblenergo (Олександрівські ЕМ) | kirovohrad | https://kiroe.com.ua/ | 400 | 2026-03-20 .. 2026-12-02 |

Kirovohradoblenergo links 20 district channels. Most of them cross-post the same notices: the four mirrors above share 95-100 % of texts with @SvitloKropyvnytskyiMisto, and the head pages of 14 more district channels were identical, so those were not collected. Only @SvitloOleksandrivskogoRaionu has its own content. Exact cross-channel duplicates are dropped in `prelabel_rules.py` (earliest post kept).

Skipped (details in `channels.json` -> `skipped`):
- DTEK Kyiv, Odesa, Donetsk networks: their sites' robots.txt disallow all non-search-engine bots; DTEK Kyiv region and Dnipro networks: robots.txt itself is an Incapsula bot challenge. dtek.com, grids.dtek.com and yasno.ua link only bots, so no regional DTEK channel could be verified.
- Yasno: only a bot is linked.
- Kharkivoblenergo, Ternopiloblenergo: robots.txt behind a Cloudflare challenge (HTTP 403), hosts not crawled.
- Chernihivoblenergo: robots.txt unreachable (connection reset / timeout).
- Lvivoblenergo, Sumyoblenergo: JavaScript sites, no t.me link in the served HTML.
- Poltava, Vinnytsia, Volyn, Zhytomyr, Zakarpattia, Prykarpattia, Rivne, Khmelnytskyi oblenergos, CEK (Dnipro), Khersonoblenergo: no channel link (bots only, or nothing). For most of them website news was collected instead.
- @zoe_alarm (mentioned only inside a post of the Zaporizhzhia channel) and @energyofukraine (Ministry of Energy, not a utility): not used.

## 3. Websites used

| Site id | Provider | Region | List page | Articles |
|---|---|---|---|---|
| voe | vinnytsiaoblenergo | vinnytsia | https://www.voe.com.ua/news | 150 |
| hoe | khmelnytskoblenergo | khmelnytskyi | https://www.hoe.com.ua/post/novini-kompaniji | 150 |
| poe | poltavaoblenergo | poltava | https://www.poe.pl.ua/category/press/news/ | 150 |
| dtek-grids | dtek (press releases of DTEK Grids; region guessed from the text: kyiv-city, kyiv-oblast, dnipropetrovsk, odesa, donetsk, else ukraine) | auto | https://grids.dtek.com/media-center/press/ | 150 |
| roe | rivneoblenergo | rivne | https://www.roe.vsei.ua/news/ | 68 |
| volyn | volynoblenergo | volyn | https://energy.volyn.ua/pro-tovarystvo/novyny/ (+ /25/ archive) | 61 |
| zakarpat | zakarpattiaoblenergo | zakarpattia | https://zakarpat.energy/about/news/ | 54 |
| cek | cek (Центральна енергетична компанія, Dnipro) | dnipropetrovsk | https://cek.dp.ua/index.php/pres-tsentr/novyny-tovarystva.html | 47 |
| prykarpattia | prykarpattiaoblenergo | ivano-frankivsk | https://oe.if.ua/uk/articles (first page only) | 15 |

Text = title + body (title omitted where the page has no own title). `published_at` comes from page metadata where present (`published_at_precision: "datetime"`), otherwise from the date printed on the page or in the URL at 12:00 Kyiv time (`"date"`).

## 4. robots.txt results (fetched 2026-12-02 23:38 .. 2026-12-03 00:00 Kyiv time)

Raw copies: `data/_cache/outage_text/<host>/robots.txt.body`, log: `data/_cache/outage_text/robots_log.jsonl`.

| Host | HTTP | Result for our User-Agent and paths |
|---|---|---|
| t.me | 404 | no robots.txt: allowed (RFC 9309, 4xx = no restrictions). Only `/s/<channel>` pages were fetched. |
| ua.energy | 200 | allowed (`Disallow: /wp-admin/` only) |
| www.dtek.com, grids.dtek.com | 200 | allowed (`Allow: /`) |
| yasno.ua | 200 | allowed except /api/, /_next/, /cms/ |
| www.zoe.com.ua, energy.volyn.ua, www.cherkasyoblenergo.com, www.soe.com.ua | 200 | allowed |
| www.energy.mk.ua | 200 | only the Cloudflare content-signals preamble, no rules and no signal set: allowed |
| www.poe.pl.ua, www.voe.com.ua, www.roe.vsei.ua, zakarpat.energy, cek.dp.ua, kiroe.com.ua, www.ztoe.com.ua, oe.if.ua / www.oe.if.ua, ksoe.com.ua, loe.lviv.ua, poweron.loe.lviv.ua | 200 | allowed for the news / home pages used (rules only for admin, search, api, assets, query URLs on ksoe) |
| oblenergo.cv.ua | 200 (HTML page, no robots file) | no rules published: allowed |
| www.hoe.com.ua | 404 | no robots.txt: allowed |
| www.dtek-kem.com.ua, www.dtek-oem.com.ua, www.dtek-dem.com.ua | 200 | `User-agent: * Disallow: /` (only search engines allowed): NOT crawled |
| www.dtek-krem.com.ua, www.dtek-dnem.com.ua | 200 with Incapsula challenge instead of robots.txt | treated as disallow-all: NOT crawled |
| www.oblenergo.kharkov.ua, www.toe.com.ua, mev.gov.ua | 403 (Cloudflare challenge) | treated as disallow-all: NOT crawled |
| www.ksoe.com.ua | TLS host name mismatch | not crawled (ksoe.com.ua used for the check instead) |
| www.koe.kr.ua, www.energy.cn.ua, chernihivoblenergo.com.ua | DNS failure / timeout / connection reset | treated as disallow-all: NOT crawled |

Note: Python `urllib.robotparser` does not understand `*` inside paths. The wildcard rules seen (`*/shutdowns_table`, `*?delor=`, `/*?` on ksoe, `*/basket/` ...) were checked by hand: none of the fetched URLs match them.

## 5. Etiquette actually applied

- User-Agent `SvitloPlanerData/0.1 (student hackathon project, dataset research)`.
- At most 1 request per 3 s per host (timestamp file per host, shared between processes); hosts run sequentially or one thread per host.
- Every response cached under `data/_cache/outage_text/<host>/` (`.body` + `.meta.json`); reruns read the cache (Telegram history pages and articles never expire, list heads expire after 6-24 h).
- No retries, no captcha or bot-protection bypass: a challenge or 401/403/429 stops the host.
- Requests made (cached responses, incl. robots.txt): t.me 468, www.poe.pl.ua 190, www.hoe.com.ua 174, www.voe.com.ua 170, grids.dtek.com 168, www.roe.vsei.ua 84, zakarpat.energy 74, energy.volyn.ua 73, cek.dp.ua 72, oe.if.ua 17, other hosts 1-9 each.
- Incidents: before the robots check was hardened, one home page request each went to www.dtek-krem.com.ua and www.dtek-dnem.com.ua after their robots.txt had returned a bot challenge; both answered with the challenge again and nothing more was requested. www.voe.com.ua/kontakty answered 403 once during link discovery; that page was skipped.

## 6. Text processing

- Telegram: text of the message body only; line breaks kept, HTML entities decoded; view counters, reply quotes, link previews, polls, inline buttons and service messages dropped. Forwarded posts are kept with `is_forward: true` (source name not stored). Posts with empty text (photo-only) skipped. Exact duplicate texts within a channel dropped.
- Emoji and pictographs are removed (project rule: no emoji in files); keycap digits keep the digit.
- Privacy: phone numbers -> `<PHONE>`, e-mail addresses (also Cloudflare "[email protected]") -> `<EMAIL>`, company IBANs -> `<IBAN>`. Placeholders in the raw pools: Telegram 475 `<PHONE>`, 41 `<EMAIL>` (per channel in `data/outage_text/interim/fetch_stats.json`); websites 345 `<PHONE>`, 23 `<EMAIL>`, 17 `<IBAN>` (all IBANs in one Volyn post with company payment details; per site in `fetch_web_stats.json`).
- Street lists of planned works are kept (public notices).
- Instruction-like text inside posts: none found. A keyword scan found 9 posts that mention "штучний інтелект" in a news context (Ukrenergo cyber drill, DTEK AI strategy, safety training); they are ordinary data.

## 7. Files and how to re-run

From the project root (`ml/.venv/Scripts/python.exe -I`, stdlib only):

```
python -I ml/datasets/outage_text/scripts/verify_channels.py                 # re-check proofs in channels.json
python -I ml/datasets/outage_text/scripts/verify_channels.py --discover URL  # list t.me links on official pages
python -I ml/datasets/outage_text/scripts/fetch_telegram.py                  # resumable; --channels a,b --max-posts 400 --since 2025-09-01
python -I ml/datasets/outage_text/scripts/fetch_websites.py                  # resumable; --sites voe,hoe --max-items 150
python -I ml/datasets/outage_text/scripts/prelabel_rules.py                  # about 2-3 min; --selftest runs the built-in cases
```

| Path | Content |
|---|---|
| `ml/datasets/outage_text/channels.json` | verified channels, skipped utilities, website list |
| `ml/datasets/outage_text/scripts/polite.py` | robots.txt, rate limit, cache |
| `ml/datasets/outage_text/scripts/textnorm.py` | emoji removal, privacy masking |
| `data/outage_text/interim/posts_raw.jsonl` | Telegram posts (raw pool) |
| `data/outage_text/interim/posts_web_raw.jsonl` | website posts (raw pool) |
| `data/outage_text/interim/posts_prelabeled.jsonl` | rule pre-labels, annotator `rules-v1`, `reviewed: false`, `split: ""`, `rule_confidence`, `rule_hits` |
| `data/outage_text/interim/prelabel_stats.json` | counts per source, provider, channel, region, month, label |
| `data/outage_text/interim/fetch_state.json`, `fetch_stats.json`, `fetch_web_stats.json` | resume state and per-source counters |

## 8. Pool after pre-labelling (rules-v1, 2026-12-03)

Raw 5359 posts (Telegram 4514, websites 845); 1657 exact cross-channel duplicates dropped (almost all Kirovohrad mirrors) -> 3702 posts in `posts_prelabeled.jsonl` (Telegram 2857, websites 845).

| Label | Posts | high / low confidence |
|---|---|---|
| offtopic | 1795 | 1028 / 767 |
| schedule_change | 732 | 636 / 96 |
| new_schedule | 509 | 350 / 159 |
| emergency_outage | 345 | 184 / 161 |
| restoration | 321 | 95 / 226 |

Low-confidence share 38.1 %. Months: 2025-09..2026-02 together 163 posts (website only), 2026-03..2026-09 1572, 2026-10 542, 2026-11 1336, 2026-12 89. Rule labels are drafts and were not checked against gold labels.

## 9. Known limits

- Coverage is uneven: no Kharkiv, Lviv, Sumy, Ternopil, Chernihiv, Kherson, Zhytomyr, Odesa-only or Kyiv-city-only utility source. Kyiv, Kyiv oblast, Dnipro and Odesa appear through @dtek_ua, @Ukrenergo and DTEK Grids press releases; Ternopil, Kharkiv, Sumy and others appear only as REGION mentions in national posts.
- With 400 posts per channel, Telegram history reaches back only to March-June 2026; the 2025-09 .. 2026-02 period is covered by website news only.
- Website news is more PR-heavy (more `offtopic`) and longer than Telegram posts; Zakarpattia pages glue some bold fragments without spaces (source markup).
- `source_url` uses `https://t.me/<channel>/<id>` as the task asked; FORMATS.md shows `https://t.me/s/<channel>/<id>`.
- `region` uses the agreed short ids (`kyiv-oblast`, `dnipropetrovsk`, `volyn`, ...) while `server/regions.py` currently spells most of them with an `-oblast` suffix (`volyn-oblast`); `channels.json` keeps both (`region`, `server_region_id`).

## Исключение zakarpat.energy (2026-12-03 00:32, d7n4)

robots.txt основного сайта Закарпаттяобленерго (zakarpat.energy) запрещает весь сайт для ClaudeBot, Claude-User и Claude-SearchBot. Наш User-Agent там не указан, но сборщик соблюдает и такие запреты, поэтому явный отказ оператора соблюдаем: 54 новости с zakarpat.energy удалены из всех промежуточных файлов, кэш страниц удалён (оставлена только копия robots.txt как обоснование). До этого сборщик сделал к сайту около 73 запросов с паузой 3 с.

С этого момента `scripts/polite.py` пропускает URL, только если robots.txt разрешает его и для нашего токена, и для токенов ClaudeBot и Claude-User.

Отдельно (честно): при первом проходе сборщик принял страницу защиты от ботов вместо robots.txt за «правил нет» и по одному разу запросил главные страницы dtek-krem и dtek-dnem; оба раза пришла та же страница защиты, больше запросов к ним не было, данные оттуда не используются.
