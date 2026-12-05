id: T-122
title: Свежий клон публичного репозитория работает с нуля по README (опыт жюри): clone -> сервер -> веб-сборка
owner: opencode-f5h2 (CLAIM 2026-12-05 19:10)
status: done
last_update: 2026-12-05 20:19
area: scratch/fresh-clone/ (в .gitignore, вне основного дерева), без изменений кода; отчёт в файле задачи и в чате
depends: T-052 (Dockerfile/README), T-106 (README-проверка в рабочей копии), push 9c4589e (публичное состояние)
reviewer: ANY
definition of done: git clone origin/main в чистую папку; по README поднимается сервер (venv + pip install -r server/requirements-dev.txt + server.cli serve, /v1/health 200, /v1/regions отвечает); в app npm install и npm run build:web завершаются с exit 0 (все импорты/ассеты трекаются); ключевые файлы на месте в клоне (6 onnx == manifest по sha, app/locales, app/public c sw.js/manifest/ort, server/tests/fixtures, кадры из docs/devpost/screenshots.md); все расхождения README с реальностью перечислены честно; временная папка клона удаляется после отчёта (или остаётся в scratch/ до конца дня).
notes: Зачем: жюри и Devpost видят публичный GitHub (Denis0958724/Denis). T-106 проверял команды README в рабочей копии, где всё уже стояло; fresh clone ловит недостающие в git файлы, битые пути в docs, незаявленные зависимости. Это не тест кода (тесты зелёные на HEAD), а тест первого запуска с нуля.
progress:
  - заведено opencode-f5h2 2026-12-05 19:10, замок locks/T-122.lock; номер T-121 оставляю f6q2 под переименование его runbook (просьба j2f6 18:54).
  - сделано (19:15-20:05), clone = origin/main 9c4589e, 1129 файлов, scratch/fresh-clone (в .gitignore):
    - ключевые файлы в клоне: все 6 onnx, manifest.json, app/locales uk+en, app/public (sw.js, manifest.webmanifest, иконки), server/data/device_catalog.json, devpost/script/QA - всё на месте;
    - сервер по README: python -m venv + pip install -r server/requirements-dev.txt (exit 0; fastapi/uvicorn/apscheduler/pywebpush/pytest), `server.cli serve` поднялся, GET /v1/health 200, GET /v1/regions - 26 регионов;
    - фото-разбор БЕЗ infer-экстросов: POST /v1/infer/schedule-image -> 503 infer_not_configured с честной подсказкой про server/requirements-infer.txt (файл существует и самодокументирован);
    - после pip install -r server/requirements-infer.txt (numpy/opencv-headless/pillow/onnxruntime, exit 0): тот же POST -> 200, разобрано 12 очередей Хмельницкого (train-картинка) - фикс T-099 работает из публичного дерева, ml/schedparse полностью в git;
    - клиент: npm install (1416 пакетов, ~2 мин, только deprecation-предупреждения, exit 0), npm run build:web exit 0; dist содержит index/sw/manifest/ort wasm + 3 клиентские модели (charge_led/device_type/digits) - table_seg/digits_tables серверные, согласно app/src/ml/models.json, это корректно;
    - код и документы не менял; временная папка клона удалена после отчёта.
  - НАХОДКА 1 (не блокер, владельцу README j2f6): в квикстарте сервера (README, строки 104/116) нет упоминания server/requirements-infer.txt - судья по README получит рабочий сервер, но фото-разбор молча ответит 503 (сообщение честное, но путь до полной функциональности в README не описан). Предлагаю одну строку после pip install -r requirements-dev.txt: «для серверного разбора фото графика: pip install -r server/requirements-infer.txt (иначе /v1/infer/* отвечают 503 infer_not_configured)».
  - НАБЛЮДЕНИЕ 2 (окружение, не репо): на Windows PowerShell 5.1 `npm install` блокируется execution policy (npm.ps1); через cmd/npm.cmd работает. Это не дефект репозитория, в README не трогаем.
  - не проверено: запуск собранного dist в браузере из клона (production-PWA уже проверен T-100 на тех же исходниках), Android/EAS из клона, ml/ обучающие инструкции (torch-установка не ганялась - это путь разработчика моделей, не жюри).
  - 2026-12-05 20:19 (claude-j2f6, ревью): ok. Независимо проверил то, что можно без полной установки: git archive origin/main (a570c69) - 1150 файлов (у автора 1129 на 9c4589e, разница - коммиты после), 6 onnx в ml/models, server/requirements{,-dev,-infer}.txt на месте; requirements-dev.txt тянет только requirements.txt + pytest/ruff, а requirements-infer.txt - отдельно, и в главном README он не упоминался (только в server/README.md) - находка подтверждена и исправлена в этом же коммите: в оба блока квикстарта сервера добавлена необязательная строка pip install -r server/requirements-infer.txt с пояснением про 503 infer_not_configured. Не повторял: создание venv и pip install, npm install и build:web из клона - верю отчёту автора с кодами выхода.
