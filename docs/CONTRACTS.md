# CONTRACTS: что согласовано между зонами

Версия 1 от 2026-12-02 (claude-q4x7). Меняется только через запись в `DECISIONS.md` и сообщение `DECISION` в чате. Владельцы зон не должны "чуть-чуть" менять формат у себя.

Единицы везде: время в часовом поясе Europe/Kyiv с явным смещением, энергия в Вт·ч, мощность в Вт, заряд как доля 0..1 в данных и `75 %` в интерфейсе.

## 1. Время и график (владелец: backend)

Слоты хранятся как "стенные часы" Kyiv за одну календарную дату. Если `status` равен `schedule`, слоты покрывают всю дату без дыр и пересечений, от `00:00` до `24:00`, шаг любой кратный 30 минутам (допустимо и 15). Время конца суток записывается как `24:00`. Если `status` другой, `slots` пустой массив.

```json
{
  "region": "kyiv-city",
  "provider": "dtek-kyiv",
  "queue": "3.1",
  "date": "2026-12-05",
  "status": "schedule",
  "slots": [
    {"start": "00:00", "end": "04:00", "state": "on"},
    {"start": "04:00", "end": "08:00", "state": "off"},
    {"start": "08:00", "end": "24:00", "state": "maybe"}
  ],
  "source_url": "https://...",
  "fetched_at": "2026-12-05T13:02:11+02:00",
  "version_hash": "sha256:...",
  "kind": "official|forecast|photo"
}
```

- `status` (добавлено 2026-12-02 после разведки h4v7: Yasno отдаёт для Киева статус экстренных отключений с пустыми слотами): `schedule` график действует и слоты заполнены; `waiting` график на эту дату ещё не опубликован; `emergency` действуют экстренные отключения, график не применяется. Для `waiting` и `emergency` клиент показывает честную плашку, планировщик переходит в режим `economy` или `emergency` (раздел 3).
- `state`: `on` свет есть, `off` света нет, `maybe` возможно (подчёркиваем неопределённость, не угадываем).
- `kind`: `official` (взято из официального источника), `forecast` (источник сам называет прогнозом или условным графиком), `photo` (распознано с картинки пользователя, нужна проверка глазами).
- `version_hash` считается по каноническому JSON (region, provider, queue, date, status, slots) и не зависит от `fetched_at`. Поле `status` входит в хэш, иначе переход `waiting` в `emergency` (слоты пустые в обеих версиях) не дал бы новой версии и push (решение D-008).
- Необязательные поля для экрана Графік (D-008): `changed_at` (ISO, когда версия поменялась), `previous_slots` и `previous_status` (прежняя версия того же дня, чтобы показать зачёркнутое старое время и подпись "змінено о 13:40").
- Переходы на летнее и зимнее время: слоты остаются стенными. Клиент переводит их в моменты времени библиотекой с базой tz (Europe/Kyiv); несуществующие часы сжимаются, повторяющиеся не дублируются. В декабре это не мешает.
- Идентификаторы: `region` это slug `kyiv-city`, `kyiv-oblast`, `dnipropetrovsk`, `odesa`, `kharkiv`, `lviv`, `zaporizhzhia` и т.д. (латиница, нижний регистр, дефис). `provider` это `<оператор>-<регион>`. В регионе может быть несколько операторов с разными наборами очередей (Днепропетровская: ДТЕК ДнЕМ и ЦЕК): поэтому в `/schedule`, `/schedule/history` и `/push/subscribe` есть необязательный `provider` (по умолчанию первый оператор региона), а очереди лежат в `providers[].queues` (D-008). `queue` это строка `"3"` или `"3.1"`; у Киева и ДТЕК формат `N.M`. Допустимые очереди региона отдаёт `/v1/regions`.

## 2. API v1 (владелец: backend, потребитель: app)

Базовый путь `/v1`. Формат JSON UTF-8, ошибки `{"error": {"code": "...", "message": "..."}}`. OpenAPI публикуется FastAPI, клиентские типы генерируются из него в `app/src/api/generated/`. Клиент обязан работать без сервера (офлайн), поэтому каждый ответ содержит `updated_at` и клиент хранит последний.

| Метод и путь | Назначение |
|---|---|
| `GET /health` | `{status, time, version}` |
| `GET /regions` | список регионов: `{id, name_uk, name_en, providers[{id, name, coverage}], queues[], coverage}` где `coverage` одно из `auto`, `manual`, `photo` |
| `GET /schedule?region=&queue=&from=YYYY-MM-DD&days=N` | `{region, provider, queue, days: ScheduleDay[], updated_at, version_hash, changes_today: int}` |
| `GET /schedule/history?region=&queue=&date=` | версии графика на дату: `[{version_hash, fetched_at, slots}]` |
| `GET /outage/status?region=&queue=` | `{state: none|suspected|confirmed, since, sources[], alert_active: bool, risk: low|elevated|high}`; `confirmed` только от официального источника (статус emergency в графике или пост официального канала), отметки пользователей дают максимум `suspected` с числом отметок за 10 минут (D-015) |
| `POST /outage/report` | анонимная отметка `{region, queue, state: off|on, device_id_hash}` (согласие, лимиты, без IP в логах); `204` |
| `POST /push/subscribe` | `{kind: expo|webpush, token|subscription, region, queue, lang, lead_minutes}`; `204` |
| `GET /push/vapid-key` | `{public_key, updated_at}` для Web Push; `503 web_push_not_configured`, пока ключей нет |
| `DELETE /push/subscribe` | отписка тем же телом без `lead_minutes` |
| `GET /catalog/devices` | каталог устройств (тот же файл, что в приложении) |
| `POST /infer/device`, `POST /infer/charge`, `POST /infer/schedule-image` | запасной инференс (multipart image); тот же JSON, что у моделей на устройстве (раздел 5) |

### 2.1 Поиск группы по адресу (T-050, решение D-014)

Только в регионах, где `address_lookup` равен `true` в `/regions` (Киев и Днепропетровская через YASNO). Все три метода POST с телом JSON, тело не логируется, сервер не хранит запросы:

| Метод и путь | Тело | Ответ |
|---|---|---|
| `POST /address/search` | `{region, provider, q}` | `{streets: [{id, name}]}` |
| `POST /address/houses` | `{region, provider, street_id}` | `{houses: [{building_id, number}]}` |
| `POST /address/group` | `{region, provider, building_id}` | `{building_id, days: [{date, queue}], updated_at}` |

Клиент хранит только `building_id` и подписи, раз в сутки и при push вызывает `/address/group` и подставляет полученную `queue` в `/schedule`. Ручной выбор группы доступен всегда.
Push (данные, не текст): `{type: schedule_changed|outage_confirmed|outage_restored, region, queue, date, version_hash}`. Текст уведомления сервер собирает на языке подписки (`lang`) из собственных строк в `server/i18n/`. При получении push клиент обновляет кэш, пересчитывает план и локальные уведомления.

## 3. Устройства, нагрузки, план (владелец: planner = q4x7, типы лежат в `app/src/domain/types.ts`)

```ts
type DeviceKind = 'powerbank' | 'power_station' | 'laptop' | 'smartphone' | 'tablet'
  | 'router' | 'ups' | 'rechargeable_lamp' | 'battery_12v' | 'other';

interface Device {
  id: string;
  kind: DeviceKind;
  name: string;
  catalogId?: string;            // запись из device_catalog.json
  capacityWh: number | null;     // null = у устройства нет своей батареи (роутер без UPS)
  level: number;                 // 0..1, текущий заряд
  levelAt: string;               // ISO, когда заряд был снят или введён
  levelSource: 'manual' | 'photo' | 'estimate';
  chargeInputW: number;          // реальная мощность зарядки устройства от розетки
  outputW?: number;              // максимальная отдаваемая мощность (станции, UPS, павербанки)
  drawW?: number;                // собственное потребление в рабочем режиме (ноутбук, роутер, лампа)
  poweredBy?: string | null;     // id другого устройства, от которого оно питается без света
  priority: 1 | 2 | 3 | 4;       // 1 связь, 2 свет, 3 работа и учёба, 4 прочее
  personal?: PersonalEstimates;  // уточнения из personal_energy
}

interface PlanAction {
  id: string;
  at: string;                    // ISO, когда сделать
  kind: 'charge' | 'unplug' | 'switch_to_economy' | 'check';
  deviceId: string;
  targetLevel?: number;          // до какой доли заряжать
  durationMin?: number;          // сколько займёт зарядка
  reasonKey: string;             // ключ i18n, например plan.reason.nextWindow
  reasonParams: Record<string, string | number>;
}

interface PlanForecast {
  deviceId: string;
  priority: 1 | 2 | 3 | 4;
  idle: boolean;                 // на устройстве ничего не висит, прогноз не показываем
  runsUntil: string | null;      // ISO; null = хватает на весь горизонт
  autonomyH: number | null;      // часов от текущего заряда без света (до 72), null если idle
  economyRunsUntil?: string | null; // при отключении нагрузок низкого приоритета, только если помогает
}

interface Plan {
  generatedAt: string;
  horizonHours: number;          // 24 или 48
  mode: 'normal' | 'economy' | 'emergency';
  actions: PlanAction[];         // отсортированы по времени
  forecasts: PlanForecast[];
  warnings: { key: string; params: Record<string, string | number> }[];
}
```

Планировщик не содержит текстов, только ключи i18n и параметры. Все строки лежат в `app/locales/{uk,en}.json` в разделе `plan.*`. Планировщик это чистая функция `buildPlan(input): Plan` без доступа к времени и сети (время передаётся в `input.now`), поэтому тесты детерминированы.

## 4. Хранилище клиента (владелец: frontend)

`expo-sqlite` (мобильные) и IndexedDB или sqlite wasm (веб). Таблицы: `devices`, `device_samples` (история замеров заряда для personal_energy), `schedule_cache` (последний ответ по ключу region+queue), `settings`, `plan_cache`. Источник правды для домена это функции в `app/src/domain/`; экраны не пишут SQL напрямую.

## 5. Модели: вход и выход (владелец: ml-vision, ml-text)

Файлы `ml/models/<name>.onnx` (INT8 или FP16, до 15 МБ каждый) и реестр `ml/models/manifest.json`: `{name, version, file, sha256, size_bytes, input, output, metrics, license}`. Клиент читает реестр, а не угадывает имена.

- `device_type`: вход NCHW float32 `[1,3,224,224]`, нормализация ImageNet; выход логиты по классам в порядке `powerbank, power_station, laptop, smartphone, tablet, router, ups, rechargeable_lamp, battery_12v, other`. Клиент применяет softmax; уверенность ниже порога из manifest значит "оберіть тип" и три лучших.
- `charge_reader`: результат `{mode: led|display|screenshot, percent: {value, min, max}, segments?: {total, lit}, confidence, box?: [x,y,w,h]}`; при `confidence` ниже порога возвращается `null` и клиент просит ввести вручную.
- `schedule_image_parser`: отдаёт `{days, region, provider, date, cell_confidence_min, notes}`: days - записи вида ScheduleDay (`kind: "photo") без региона и провайдера, если вызывающий их не знает - клиент подставляет свои из раздела 1; `date` - ISO или null (год не выдумывается); cell_confidence_min - минимальная уверенность по слотам.
- `outage_text` (работает на сервере): `{type: new_schedule|schedule_change|emergency_outage|restoration|offtopic, entities: {region, places[], queues[], start, end}, confidence}`.
- `personal_energy` (в клиенте, чистый TS): вход история замеров устройства, выход `PersonalEstimates {capacityScale, chargeRateScale, drawW, sigma, n}`; персональные данные не уходят с устройства.

## 6. Строки и слова (владелец: frontend, переводит и вычитывает: r8t3)

Все строки только в `app/locales/uk.json` и `en.json`, ключи совпадают. В продукте запрещены слова и образы ИИ (раздел 3 главного промта и 02_ДИЗАЙН.md). Это же касается текста push-уведомлений сервера. В коде тест `i18n.test.ts` проверяет: ключи совпадают, нет запрещённых слов, нет эмодзи.
