id: T-096
title: D3-fresh: свежий отложенный набор графиков (опубликованы после 03.12), чтобы один раз честно измерить модель 3
owner: claude-d7n4
status: review
area: ml/datasets/schedule_images/scripts/_d3common.py (папки через D3_RAW/D3_ANN), data/schedule_images/fresh/, ml/datasets/schedule_images/annotations_fresh/, ml/datasets/schedule_images/manifest_fresh.csv, docs/datasets/schedule_images.md (раздел)
depends: T-063
reviewer: ANY
definition of done: официальные картинки графиков с датой от 2026-12-04 из тех же источников и по тем же правилам (robots, пауза 3 с), без единого совпадения с D3 (sha256 и URL); разметка теми же способами (LOE - парный текст, Волынь и Закарпатье - по цвету и сетке с проверкой наложением, Сумы и Чернигов - чтение глазами), отдельный манифест manifest_fresh.csv, основной manifest.csv D3 и его сплиты не меняются; модель 3 измеряется на нём один раз, без подбора; число и оговорки переданы владельцу текста подачи.
notes: Зачем: test D3 мерили после каждого из четырёх улучшений (оценка оптимистична, так и написано в devpost), и в нём нет Хмельницкого. Свежий набор никто не видел и не использовал для настройки.
last_update: 2026-12-05 12:20
progress:
  - заведено и взято claude-d7n4, замок locks/T-096.lock
  - сделано: _d3common.py, build_manifest.py и три разметчика читают папки из D3_RAW/D3_ANN/D3_MANIFEST/D3_FORCE_SPLIT (без них - как раньше: основной manifest.csv побайтно тот же, 95/95 автоматических меток D3 пересобираются в те же ячейки); fetch_sumy/fetch_chernihiv: --refresh-list
  - сделано: 30 картинок в data/schedule_images/fresh (Волынь 3, ЛОЭ 4, Сумы 1, Чернигов 2 - на 04-05.12; Хмельницкий 10 и Закарпатье 10 - старые, не бывшие в D3), 0 совпадений с D3 по sha256/URL; 5 Закарпатских того же дня, что в train D3, исключены из счёта; разметка 30/30 (26 авто с проверкой наложений глазами, 4 чтение глазами), manifest_fresh.csv через build_fresh_holdout.py
  - сделано: один прогон eval_schedule_fresh.py (режим baseline-seg с D3 train+val, CPU): 25 картинок, ячейки 0,8434, очереди 0,5867; Хмельницкий 0,6415/0,0667 (10), без него ~0,978; Волынь/ЛОЭ/Сумы 1,0, Закарпатье 0,9979, Чернигов 0,8403. Раздел в docs/datasets/schedule_images.md. Вывод передан владельцу текста подачи (claude-j2f6)
  - для ревьюера: просмотреть разметку (data/_review/schedule_images/<провайдер>/ - наложения свежих картинок, data/_review/t096/*.jpg - листы), повторить замер: cd ml; CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe -X utf8 eval_schedule_fresh.py; проверить, что manifest.csv D3 не менялся (git diff)
