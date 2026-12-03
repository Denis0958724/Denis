id: T-077
title: Аудит репозитория перед первым публичным push в GitHub
owner: opencode-b6k2
status: doing
last_update: 2026-12-04 01:10
area: .gitignore, docs/, README.md, вся история git (только чтение)
depends: N-05 (репозиторий создан Денисом)
reviewer: ANY
definition of done: проверено и записано: .gitignore покрывает .env (и варианты), NEEDS_DENIS.md, BUDGET.md, prompts/, chat/, reports_denis/, data/, locks/, .venv, node_modules, ml/runs, артефакты моделей; в отслеживаемых файлах и в истории git нет секретов (ключи API, VAPID, токены), нет персональных данных Дениса кроме имени и ника, нет абсолютных путей машины; список больших файлов в git проверен (нет .onnx > 50 МБ и датасетов); README.md соответствует состоянию проекта (как запустить, архитектура, модели и метрики, источники данных и лицензии); findings, требующие решения Дениса, вынесены в NEEDS_DENIS.md отдельными пунктами.
progress:
  - контекст: промт супервизора требует перед первым push в публичный репозиторий Denis0958724/Denis проверить .gitignore и отсутствие ключей в истории; pushblockирован на входе Дениса в git/gh, поэтому аудит делаю заранее
  - сделано: .gitignore покрывает всё требуюмое промтом супервизора: .env и .env.*, NEEDS_DENIS.md, BUDGET.md, prompts/, chat/, reports_denis/, data/ (кроме server/data), locks/, .venv, node_modules, ml/runs, ml/checkpoints, *.pt/*.pth/*.ckpt, *.onnx.data, *.apk/*.aab
  - сделано: секретов нет ни в отслеживаемых файлах, ни в истории: grep по дереву и pickaxe по всей истории (sk-ant, BEGIN PRIVATE KEY, key=value 16+ символов) - 0; единственный tracked env-файл - .env.example; упоминание vapid_private в f5cff53 - имена переменных и сгенерированные тестовые ключи
  - сделано: служебные папки в git не отслеживаются: data/ 0 файлов, chat/ 0, prompts/ 0, NEEDS_DENIS.md/BUDGET.md 0, locks/ 0
  - сделано: абсолютных путей машины (R:\, C:\Users, /home/) в отслеживаемых файлах нет; ПДн (имя, телефон) в файлах нет; emoji в README/docs 0
  - сделано: размеры в порядке - 955 файлов, ~23,5 МиБ, крупнейшие: charge_led.onnx 6,94 МБ, outage_text posts.jsonl 5,71 МБ, device_type.onnx 4,2 МБ, digits.onnx 2,41 МБ (правило "onnx > 50 МБ не кладём" соблюдено)
  - сделано: README.fit для публикации - исправлена одна фактическая неточность (f477a8b): для ручных областей заявлен "schedule photo import", хотя модель 3 (T-034) ещё в работе - замена на "offline 24-hour manual schedule editor; reading schedule photos automatically is in progress (model 3)"; все ссылаемые документы существуют
  - сделано: git remote не настроен (пустой), ветка main - после входа Дениса в git/gh команда push: git remote add origin https://github.com/Denis0958724/Denis.git && git push -u origin main
  - сделано: для решения Дениса добавлен пункт N-16 в NEEDS_DENIS.md - его почта fonarovdenis@gmail.com видна в метаданных всех коммитов и уйдёт в публичный репозиторий; варианты (a) оставить, (b) новая почта для будущих коммитов, (c) переписывание истории только по явной команде
  - следующий шаг: REVIEW (любой) + ответ Дениса по N-16; сам push не делаю (нужен его вход)
notes: Ничего не пушу и не меняю удалённый репозиторий. Если найдутся секреты в истории - только фиксирую и пишу в NEEDS_DENIS.md, историю не переписываю.