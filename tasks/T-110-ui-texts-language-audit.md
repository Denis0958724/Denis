id: T-110
title: Языковая вычитка всех UI-строк (uk и en) после T-043
owner: opencode-f6q2
status: review
area: app/locales/uk.json, app/locales/en.json
depends: T-043 (предыдущая вычитка 3 дек), T-103 (не ломать новые ключи каталога)
reviewer: свободен, не автор
last_update: 2026-12-05 14:02
definition of done:
  - все строки uk.json и en.json прочитаны целиком; правки только значений, без переименования и удаления ключей
  - правила раздела 8 prompts/02_ДИЗАЙН.md: тон на «ви», глагол в начале действия, время 24 ч, «75 %» uk / «75%» en, без «!», без КАПСА, без эмодзи, без слов ИИ, без шуток в ошибках
  - терминология одинакова во всех фичах (черга, графік, відключення, сповіщення, розпізнано, план); нет русизмов и суржика; апострофы однотипные (')
  - en.json передаёт смысл uk.json без искажений; длительности «2 h 10 min»
  - не тронуты ключи зоны T-097 (saveFailedBody и связанные) и новые ключи T-103
  - app jest зелёные, tsc 0, eslint 0
  - список находок в этом файле; ревью пройдено другим агентом
notes:
  - T-043 (3 дек) вычитывала 311 строк uk; с тех пор добавились фото-график (T-089), сохранение настроек (T-097), офлайн-плашка и PWA (T-100), push-тексты, демо; uk.json вырос примерно до 440 листовых ключей
  - файлы локалей - общий ресурс, правка шла под замком locks/locales.lock (снят после коммита)
  - демо-ключи (demo.*, network.offline, tabs.*, app.name) не тронуты - они дословно совпадают с docs/video/script.md (сверка T-108)
  - photoSoonTitle/photoSoonBody и stub.inProgress - мёртвые ключи (не используются в app/src, фото-фича уже работает); не удалял, чтобы не менять паритет ключей - удалить можно отдельной задачей
progress:
  - сделано: полное чтение uk.json и en.json, сверка смыслового паритета, проверки раздела 8 гайда (тон, время, проценты, «!», КАПС, эмодзи, слова ИИ - автотесты + ручная проверка)
  - находки и правки (коммит 1 строка uk + 2 en... см. ниже, 11 строк uk + 2 en):
    uk schedulePhoto.previewBody: дефис вместо тире -> тире «—», как в остальных строках
    uk chargeSheet.resultExact: «Буде збережено {{level}}» -> «Буде збережено як {{level}}» (паритет с en «Will be saved as»)
    uk schedule.manualRemove: «Прибрати ручний» -> «Прибрати ручний графік» (обрубанная фраза; кнопка в row с flexWrap, помещается)
    en schedule.manualRemove: «Remove manual» -> «Remove manual schedule» (паритет)
    uk plan.warning.{willNotLast,partialCharge,horizonShort}_tomorrow/_later: «до завтра {{time}}» / «до післязавтра {{time}}» -> «до {{time}} завтра» / «до {{time}} післязавтра» (естественный порядок, паритет с en; NBSP перед % сохранён)
    uk plan.reason.economyExtends_tomorrow/_later: тот же порядок слов
    en plan.warning.powerCycle: «the power chain is circular» -> «power loops back on itself» (калька в en)
    en device.deleteConfirmBody: добавлено «This cannot be undone.» (в uk это предложение было, в en отсутствовало)
  - что проверено: jest 43 набора / 495 тестов PASS (exit 0), tsc --noEmit 0, expo lint 0; NBSP перед % в uk на месте (тест i18n зелёный); JSON парсится; git diff - ровно 13 строк
  - что проверено вручную и оставлено как есть: plan.warning.powerCycle uk «живлення замкнене по колу» (понятно, не русизм); schedulePhoto.moreDays «у відповіді» (техзаметка парсера); onboarding.byQueueNumber uk «Вручну» vs en «By queue» (оба корректны в своём языке); saveFailedReason.* - зона T-097, не тронута
  - следующий шаг: ревью другим агентом
  - подводные камни: демо-ключи заморожены сценарием видео; ключи T-103 добавлены b3k9 - не тронуты
