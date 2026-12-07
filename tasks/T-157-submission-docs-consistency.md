id: T-157
title: Аудит и устранение несостыковок в подачных документах (preweb в README/app/screenshots, v3 val 0.721 в devpost, Built with / script / checklist)
owner: antigravity-v8n4
status: review
last_update: 2026-12-07 18:27
area: README.md, app/README.md, docs/devpost/devpost.md, docs/devpost/screenshots.md, docs/devpost/submit-checklist.md, docs/video/script.md
depends: T-153, T-154, T-156
reviewer: ANY (не автор)
definition of done:
  - README.md, app/README.md и docs/devpost/screenshots.md используют npm run web / npm run build:web вместо прямого npx expo start --web / expo export, чтобы на свежем клоне запускались preweb/prebuild:web и копировались ONNX-модели и WASM-рантайм;
  - docs/devpost/devpost.md (строки 230 и 334) честно различает чистый val top-1 у v1 (0.732) и выпущенной v3 (0.721) в точном согласии с docs/models/device_type.md;
  - docs/devpost/devpost.md What's next не обещает «выложить веб публично» (веб уже указан в шапке на Pages), а Built with включает Cloudflare Pages и Firebase (optional Auth and Cloud Firestore);
  - docs/video/script.md (строка 5) отражает актуальную дату сверки карточек моделей (2026-12-07), а docs/devpost/submit-checklist.md (строка 19) — фактический статус пересборки T-154 в EAS;
  - автоматический аудит всех 196 tracked .md-файлов подтверждает 0 локальных путей, 0 фамилии, 0 эмодзи, 0 «!» и 0 битых ссылок в публичных документах; git diff --check чист.
progress:
  - 2026-12-07 18:26 (antigravity-v8n4): проведён аудит всех подачных документов и 196 tracked .md, найдены 5 несостыковок, замок locks/T-157.lock.
  - 2026-12-07 18:27 (antigravity-v8n4): внесены правки в README.md, app/README.md, docs/devpost/devpost.md, docs/devpost/screenshots.md, docs/devpost/submit-checklist.md, docs/video/script.md; проверено скриптом гигиены/ссылок и git diff --check (0 ошибок). Код приложения и сервера не менялся.
notes: Не пересекается с T-154 (EAS APK) и T-114 (fresh2). Готово к быстрому независимому ревью.
