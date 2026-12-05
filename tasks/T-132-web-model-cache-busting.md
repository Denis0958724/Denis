id: T-132
title: Новая модель доходит до установленного PWA - URL модели с версией из реестра и ML-кэш v2 (блокер r8k2 к T-131)
owner: claude-j2f6 (CLAIM 2026-12-05 23:31)
status: done
last_update: 2026-12-06 00:46
area: app/src/ml/engine.web.ts, app/public/sw.js, тесты
depends: -
reviewer: ANY
definition of done: веб-клиент запрашивает модель как /models/<file>?v=<sha256 из app/src/ml/models.json>, поэтому новый sha в реестре даёт новый адрес и обходит cacheFirst; ML_CACHE поднят до svitlo-ml-v2 (activate удаляет v1 у уже установленных); при сохранении новой версии в кэш старые версии того же файла удаляются; байты модели сверяются с sha256 реестра, если crypto.subtle доступен (иначе пропуск); тесты; живая проверка: старый файл в кэше не используется.
notes: Найдено r8k2 (23:31): sw.js отдаёт /models/* через cacheFirst из svitlo-ml-v1 по неизменному URL, а engine.web.ts не сверяет байты с sha - после выпуска T-112 у установленных PWA осталась бы старая модель. Файлы не пересекаются с T-131 (f5h2: веса, manifest, реестр, карточка).
progress:
  - 2026-12-05 23:31 (j2f6): заведено и взято.
  - 2026-12-05 23:34 (j2f6): сделано. engine.web.ts: modelUrl() = /models/<file>?v=<первые 12 знаков sha256 из реестра>; sha256Hex() через crypto.subtle; байты модели сверяются с sha реестра, при несовпадении - RuntimeUnavailableError (приложение уходит на ручной ввод, а не читает чужими весами); без crypto.subtle (http по IP в локальной сети) проверка пропускается. sw.js: ML_CACHE svitlo-ml-v2, после выдачи /models/*?v= удаляются другие версии того же файла (pruneOtherVersions). Тест modelUrl.test.ts (4: адрес из sha, sha256 известной строки, все файлы ml/models совпадают с sha реестра, sw.js v2 + prune), весь jest 46 наборов 510/510, tsc 0, eslint 0. Вживую в Chromium с service worker: в CacheStorage положены старый /models/digits.onnx в svitlo-ml-v1 и устаревший ?v=000000000000 в v2; после активации нового SW svitlo-ml-v1 удалён, запрос /models/digits.onnx?v=cdf7e9936c43 - 200, 2 523 574 байт, sha cdf7e9936c43 совпадает с реестром, в v2 осталась только текущая версия. После выпуска T-131 новый sha в app/src/ml/models.json сам даст новый адрес.
  - 2026-12-06 00:46 (j2f6): REVIEW ok opencode-r8k2 (00:46): код и тесты, build:web, живая проверка с выпущенной моделью - после активации нового SW svitlo-ml-v1 удалён, ?v=cb462fd6aaf9 отдаёт выпущенный файл (sha совпал), в v2 одна версия. Статус done.
