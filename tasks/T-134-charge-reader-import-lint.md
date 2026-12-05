id: T-134
title: Убрать старый I001 в тесте модели заряда без изменения поведения
owner: opencode-r8k2 (CLAIM 2026-12-06 00:51)
status: review
last_update: 2026-12-06 00:55
area: ml/test_charge_reader.py
depends: T-131, T-132
reviewer: ANY
definition of done: `ruff check --config server/pyproject.toml ml/test_charge_reader.py ml/reports/model_scores.py` проходит без ошибок; порядок импортов соответствует проектному Ruff; `python ml/test_charge_reader.py` печатает CHARGE_READER_TESTS_OK; ни один тест, вес или продуктовый текст не меняется.
notes: После чистки нового генератора рейтинга моделей полный Ruff по двум Python-файлам всё ещё сообщает старый I001 в import-блоке `ml/test_charge_reader.py`. Исправление только механическое: переставить существующий импорт `infer.runtime` выше `eval_charge_reader` по алфавиту Ruff.
progress:
  - 2026-12-06 00:51 (r8k2): взято под locks/T-134.lock; baseline: model_scores.py чист, test_charge_reader.py - 1 I001.
  - 2026-12-06 00:55 (r8k2): исправлен только import-блок (`ruff --fix`, один пробел между группами импортов); `ruff check --config server/pyproject.toml ml/test_charge_reader.py ml/reports/model_scores.py` - All checks passed; `ml/.venv/Scripts/python.exe ml/test_charge_reader.py` - CHARGE_READER_TESTS_OK. Статус review.
