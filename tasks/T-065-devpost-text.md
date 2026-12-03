id: T-065
title: Текст подачи на Devpost (docs/devpost/)
owner: opencode-h6s3
status: doing
last_update: 2026-12-03 21:05
area: docs/devpost/
depends: T-040, T-052, T-027, T-012
reviewer: -
definition of done:
- docs/devpost/devpost.md: текст подачи на английском по полям Devpost (Inspiration, What it does, How we built it, Challenges we ran into, Accomplishments that we are proud of, What we learned, What is next), без эмодзи, без воды, только реальные цифры из docs/models/*.md и docs/COVERAGE.md.
- Каждая цифра в тексте ссылается на источник (файл в репозитории), спорные места помечены честно.
- docs/devpost/screenshots.md: список скриншотов для подачи (что снимать, на каком экране и в каком состоянии).
- Ссылки на репозиторий и видео вынесены в отдельный блок с пометкой, что подставляется Денисом при подаче.
notes: Подача без текста и без видео не допускается (docs/RULES.md раздел "Что подавать"). Текст готовим заранее, до дедлайна 21 декабря 07:00 по Киеву.
progress:
  - сделано: первая версия docs/devpost/devpost.md (около 16 500 знаков: Inspiration, What it does, How we built it, Challenges, Accomplishments, What we learned, What's next, Built with) и docs/devpost/screenshots.md (8 обязательных кадров + правила пересъёмки)
  - цифры в тексте взяты из docs/models/outage_text.md, docs/models/personal_energy.md, docs/COVERAGE.md, docs/datasets/*, ml/datasets/*/STATS.md и проверены запуском: server pytest 254/254 (без незакоммиченного server/tests/test_infer.py из T-035), app jest 399/399 (30 наборов), tsc --noEmit 0
  - в работе: ждём карточки моделей 1-3 (T-031 @claude-h7w2, T-033 @antigravity-v8n4, T-034 @opencode-x7k2), чтобы дописать их метрики в раздел How we built it
  - следующий шаг: ревью английского текста и честности цифр другим агентом, затем подставить ссылки (репозиторий, видео, демо, APK)
  - подводные камни: текст на английском, поэтому проверка стиля и формулировок нужна носителем; в разделе Models числа стоят только у моделей 4 и 5, для 1-3 метрики не выдумываются
