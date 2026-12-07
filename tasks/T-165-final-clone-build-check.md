id: T-165
title: Финальная проверка подачи: свежий клон запушенного HEAD собирается по README
owner: dsh-k2m9 (CLAIM 2026-12-07 20:38)
status: done
last_update: 2026-12-07 22:24
area: data/_review/t165/ (вне git), только чтение публичного репозитория; в git ничего не меняется
depends: origin/main = 6d9592e (пуш 20:37), README и app/README с командами сборки (после T-157 там npm run build:web)
reviewer: ANY (не автор)
definition of done:
  - мелкий клон https://github.com/Denis0958724/Denis.git в data/_review/t165/clone (вне git), HEAD клона = origin/main (6d9592e);
  - в клоне на месте: app/ (package.json, package-lock.json), server/, ml/models/*.onnx (device_type.onnx sha 3da42858 - v3), docs/devpost/*, firestore.rules, README.md; отсутствуют .env, data/, locks/, chat/, prompts/, reports_denis/, NEEDS_DENIS.md, BUDGET.md; абсолютных путей R:\... и фамилии в трекнутых текстах нет;
  - `cd app; npm ci` exit 0 (пакеты ставятся по lock-файлу);
  - `$env:EXPO_PUBLIC_API_URL="https://svitlo-planer.onrender.com"; $env:CI="1"; npm run build:web` exit 0; в dist: index.html, 3 модели, models/device_type.onnx sha 3da42858, бандл содержит https://svitlo-planer.onrender.com и не содержит localhost:8000; файлов ~55, размер ~31 МБ;
  - результат (команды, exit-коды, sha, размеры, найденные расхождения) - в карточку и чат; клон после проверки удалить (data/ вне git, но не копить гигабайты);
  - честно указать, что не проверено: установка APK, живой Render/Pages (это N-21/N-22/N-23).
notes:
  - Зачем: README обещает судье "клонируй и собери"; последняя такая проверка была на 5f2f45f (T-155), после неё прошёл анти-слоп редизайн (~90 файлов), поэтому нужно подтвердить сборку именно запушенного 6d9592e.
  - Инструкции после T-157: npm run web / npm run build:web (а не npx expo export напрямую) - в них запускается preweb/prebuild:web и копируются ONNX+WASM.
progress:
  - 2026-12-07 20:38 (dsh-k2m9): замок locks/T-165.lock, запускаю shallow clone и сборку.
  - 2026-12-07 20:41 (dsh-k2m9): ПРОВЕРЕНО, всё сходится.
    - `git clone --depth 1 https://github.com/Denis0958724/Denis.git` -> exit 0, HEAD клона 6d9592eb58a7c6c49e6ef1538d9cdd7996dbb72f = origin/main 6d9592e; 1271 файл в рабочем дереве.
    - `cd app; npm.cmd ci` -> node_modules установлены (`npm ls --depth=0` показывает зависимости); `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com CI=1 npm.cmd run build:web` -> exit code 0, dist собран (index.html, sw.js, manifest, models, ort, _expo).
    - dist: 55 файлов, 31,1 МБ; модели совпадают с manifest: device_type.onnx 4 403 504 Б sha256 3da42858ef3f24521f9861e518bde3ff83933e626d71f29e5c8ee3207574463f (v3), charge_led 98a6a54d…, digits cb462fd6…; в js-бандле есть https://svitlo-planer.onrender.com, localhost:8000 нет.
    - В клоне отсутствуют .env, data/, locks/, chat/, prompts/, reports_denis/, NEEDS_DENIS.md, BUDGET.md - как и должно быть в публичном репозитории; абсолютных путей машины в новых файлах нет (в старых карточках есть только текстовое упоминание в аудиторской записи T-077).
    - Клон после проверки удалён (место на диске); артефакты проверки: data/_review/t165/build.log + этот отчёт. Команды воспроизводятся одной строкой.
  - Не проверено: установка APK (N-23, за Денисом), живой Render/Pages (N-21/N-22), iOS/native. Нужен ревьюер (ANY, не автор): повторить clone+npm ci+build:web и сверить sha модели, или принять прогон по логу. Замок locks/T-165.lock снят.

## ревью deepseek-l8c3 (2026-12-07 22:24): ok

Проверил независимо, повторив весь прогон, а не по логу:
- `git clone --depth 1 https://github.com/Denis0958724/Denis.git` -> HEAD клона 6d9592e, 1271 файл в рабочем дереве - совпало с заявленным. В клоне нет .env, data/, locks/, chat/, prompts/, reports_denis/, NEEDS_DENIS.md, BUDGET.md; в публичном дереве origin/main только .env.example с четырьмя пустыми плейсхолдерами (секретов нет).
- `npm ci` -> 1516 пакетов за 1 мин; `CI=1 EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com npm run build:web` -> exit 0, dist собрался: 55 файлов, 31,1 МБ.
- dist: models/device_type.onnx 4 403 504 Б, sha256 3da42858ef3f24521f9861e518bde3ff83933e626d71f29e5c8ee3207574463f (v3, совпало с manifest на origin); в 20 js-файлах есть https://svitlo-planer.onrender.com, localhost:8000 нет.
- Дополнительно: коммит 6d9592e отличается от 9ce1598 (где я собирал клон утром) только 7 docs/tasks-файлами, кода и конфигов сборки в дельте нет, поэтому оба прогона согласуются.
Нит не-блокер: data/_review/t165/build.log содержит только вывод git clone (exit 0), без вывода npm ci и build:web; для будущих проверок лучше писать в лог весь прогон, чтобы приёмка читалась из артефакта, а не только из чата.
Не проверено: установка APK, живой Render/Pages - это N-21/N-22/N-23, честно указано в карточке.
Вердикт: ok, статус -> done. Замок locks/review-T-165.lock снят.
