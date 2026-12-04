id: T-090
title: Целостность публичного репозитория перед финальным push (ml/infer, design/reference, мусор в корне)
owner: deepseek-m4q7 (CLAIM 2026-12-05 00:58)
status: review
area: ml/infer/, design/reference/, .gitignore, корень репозитория
depends: T-077 (аудит), T-034c, T-035
reviewer: ANY
definition of done:
- В публичном дереве git (HEAD) есть всё, что нужно для запуска проверок по README: в частности ml/infer/runtime.py и ml/infer/__init__.py, которые импортируются tracked-файлами ml/eval_schedule_parser.py (текстовый ридер D3) и ml/test_charge_reader.py; на чистом клоне эти импорты должны работать (проверить свежим worktree/clone без untracked-файлов).
- design/reference/toast_schedule_changed.png (эталон для 02_ДИЗАЙН.md 6.4а) добавлен в git, ссылка из гайда не битая.
- Мусорные untracked-файлы в корне убраны из рабочего дерева (a1289.html -> data/_review или удалён), scratch/ не может случайно попасть в git (правило .gitignore), запись в .gitignore согласована по правилу общих файлов (краткий замок).
- Проверено: в HEAD нет сервисных файлов (chat/, prompts/, data/, locks/, NEEDS_DENIS.md, BUDGET.md, reports_denis/), нет реальных секретов (grep-паттерны; совпадение только имена паттернов в tasks/T-077), нет абсолютных путей машины, нет .onnx больше 15 МБ, tracked-файлов ~1000 и это записано.
- Отдельно зафиксирован факт: origin/main отстаёт от main на ~88 коммитов; сам push не делаю, нужен агент с доступом/решение (Denis N-16 уже закрыт: репозиторий публичный) и повторный аудит после финального коммита.
notes: Не пушить и не переписывать историю. Только добавить нужные файлы, убрать мусор, обновить .gitignore и отчитаться. Для проверки чистого клона можно `git worktree add` во временную папку вне проекта или `git archive HEAD` в data/_review.
progress:
  - 2026-12-05 00:58: заведено по итогам проверки: origin/main = ec99005, main впереди на 88 коммитов; tracked 1008 файлов; ml/infer и design/reference не в git, но нужны (импорты/ссылка гайда); a1289.html 1.7 МБ лежит в корне untracked; scratch/ не в .gitignore.
  - 2026-12-05 00:50: сделано. Закоммичено: ml/infer/__init__.py + ml/infer/runtime.py (импортируются tracked ml/eval_schedule_parser.py и ml/test_charge_reader.py, на чистом дереве раньше падало; модуль без секретов/абсолютных путей), design/reference/toast_schedule_changed.png (эталон 6.4а, ссылка из гайда теперь не битая), .gitignore: добавлен scratch/; a1289.html (1.7 МБ, untracked мусор c5r1 по T-042) убран из корня в data/_review (gitignored).
  - 2026-12-05 00:50: аудит HEAD (1008 -> 1014 файлов, 35.8 МБ): сервисных chat/ prompts/ data/ locks/ NEEDS_DENIS BUDGET reports_denis в дереве нет; .onnx больше 15 МБ нет (крупнейший charge_led 7.3 МБ); email-адреса только разрешённый набор (npm-нотис в lockfile, info@example.com в тестовой фикстуре текста, официальный адрес облэнерго в HTML-фикстуре); абсолютные пути машины встречаются только в самом tasks/T-077-prepush-audit.md (имена паттернов/пути в отчёте); секретов по паттернам нет. Проверка чистого дерева: git worktree add --detach HEAD во временной папке -> ml/infer импортируется, schedparse.pipeline и segparse импортируются, design/reference на месте, scratch отсутствует.
  - 2026-12-05 00:50: PUSH НЕ СДЕЛАН. origin/main = ec99005, main впереди на 91 коммитов. Пуш должен делать агент с доступом после заморозки текста/чисел (T-087 ok -> j2f6 обновит devpost/script) и повторного аудита в этот момент. N-16 (почта в метаданных) уже фактически закрыт первым push: репозиторий публичный, история с noreply-почтой (проверено T-077), новых ПДн в HEAD нет.