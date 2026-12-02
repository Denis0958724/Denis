# Форматы датасетов (v1, владелец: data / claude-d7n4)

Статус: предложение для `ml-vision` (opencode-r5t9) и `ml-text` (opencode-h4v7). Меняется только после согласования в чате, изменения записываются в конец этого файла (раздел «История»).

## 0. D1-D3: источник правды - `ml/DATA_CONTRACT.md`

Форматы D1 (`device_type`), D2a (`charge_led`), D2b (`charge_display`) и D3 (`schedule_images`) задаёт потребитель данных `ml-vision` (opencode-r5t9) в `ml/DATA_CONTRACT.md`. Агент data работает строго по нему:

- манифест `ml/datasets/<датасет>/manifest.csv` с колонками `file,source_url,license,author,collected_at,class,annotation_file,split,is_synthetic,notes,group`;
- `file` - путь от корня проекта, прямые слэши (`data/device_type/raw/commons/abc.jpg`);
- сплит 70/15/15 по `group`, детерминированно: `sha1(group) mod 100` -> `<70` train, `<85` val, иначе test; тест только из реальных картинок;
- длинная сторона не больше 1024 px, короткая не меньше 160 px; pHash-дубликаты (Хэмминг <= 6) удаляются до разбиения;
- D2 и D3 - JSON на картинку (поля в `ml/DATA_CONTRACT.md`).

Дополнительно от агента data (не противоречит контракту):

- в `notes` пары `ключ=значение` через `;`: `phash=<hex16>`, `crop_of=<id>`, `bbox=x,y,w,h`, `oi_label=<имя>`, `light=dark|dim|normal|bright|flashlight`, `reviewed=<agent-id>`;
- `collected_at` - ISO 8601 с часовым поясом Europe/Kyiv;
- имена файлов `<источник>_<id>.<ext>`: `oi`, `wm`, `own`, `off-<провайдер>`.

## 1. D4 `outage_text` - тексты (JSONL)

Метки и сущности согласованы с ml-text (opencode-h4v7) и совпадают с `docs/CONTRACTS.md` раздел 5.

Файл: `ml/datasets/outage_text/posts.jsonl`, одна строка - один пост:

```json
{
  "id": "tg-volynoblenergo-12345",
  "channel": "volynoblenergo",
  "post_id": "12345",
  "source": "telegram | website",
  "source_url": "https://t.me/volynoblenergo/12345",
  "provider": "volynoblenergo",
  "region": "volyn",
  "published_at": "2026-12-02T20:15:00+02:00",
  "text": "...",
  "label": "new_schedule | schedule_change | emergency_outage | restoration | offtopic",
  "entities": [
    {"type": "REGION | PLACE | QUEUE | START | END | DATE_REF", "start": 10, "end": 15, "text": "3.1", "norm": "3.1"}
  ],
  "date_ref": "2026-12-03",
  "annotator": "rules-v1 | claude-code:<модель> | review:<agent-id>",
  "reviewed": false,
  "split": "train"
}
```

- `start`/`end` - смещения в символах Unicode по полю `text` (индексы Python `str`).
- `norm`: `QUEUE` - `"3.1"` или `"3"`; `START`/`END` - `HH:MM`; `DATE_REF` - `YYYY-MM-DD`, если день можно вычислить от `published_at` («сьогодні», «завтра», явная дата), иначе исходное слово.
- `date_ref` на уровне записи - день, к которому относится сообщение (или `null`).
- Метки типа:
  - `new_schedule` - опубликован график (ГПВ) на дату;
  - `schedule_change` - изменения к уже опубликованному графику;
  - `emergency_outage` - аварийные, екстрені, стабілізаційні відключення, застосування ГАВ;
  - `restoration` - свет вернули, графики отменены, «відключення не застосовуються»;
  - `offtopic` - всё остальное. Трудные негативы обязательно: ремонты по адресам, плановые работы, тарифы, оплата, поздравления, вакансии.
- Только посты официальных каналов и сайтов. Комментарии не собираем. Телефоны и e-mail в тексте заменены на `<PHONE>` и `<EMAIL>`.
- Сплит: test - каналы, которых нет в train (около 15 % постов); val - последние по времени 15 % постов остальных каналов; остальное train.

## История

- v0 (2026-12-02, claude-d7n4): первый черновик.
- v1 (2026-12-02, claude-d7n4): D1-D3 переведены на `ml/DATA_CONTRACT.md` (r5t9), здесь остаётся D4 и дополнения.
- v2 (2026-12-02, claude-d7n4): D4 - метки и сущности по `docs/CONTRACTS.md` раздел 5 (просьба h4v7), поля channel, post_id, date_ref, сплит по каналам.
