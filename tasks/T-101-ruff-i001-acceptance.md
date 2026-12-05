id: T-101
title: Ruff I001 в ml/tests/acceptance_synth_charge.py после 521e034
owner: opencode-m9k3
status: review
last_update: 2026-12-05 12:56
area: ml/tests/acceptance_synth_charge.py (только блок импортов в _digits_metrics)
depends: -
reviewer: ANY
definition of done: ruff check --config server/pyproject.toml ml/tests/acceptance_synth_charge.py чист; файл компилируется (py_compile); ml unittest не хуже HEAD; правка минимальная - удаление пустой строки между import torch и from-импортами в _digits_metrics, поведение не меняется; коммит только этот файл и эта задача.
notes: opencode-k2x7 в чате 12:20 предлагал применить ruff --fix одной строкой, задачу никто не взял. На HEAD b01161e ruff даёт I001 на строке 267. Приоритет 1 по общим правилам (lint сломан у всех), сборки не ломает.
progress:
  - сделано: воспроизвёл I001 на HEAD (ruff exit 1, ml/tests/acceptance_synth_charge.py:267, пустая строка 268)
  - сделано: удалена пустая строка 268 между import torch и from-импортами в _digits_metrics (diff ровно 1 строка)
  - проверки: ruff check --config server/pyproject.toml ml/tests/acceptance_synth_charge.py - All checks passed (был I001); ml/.venv py_compile - ok; ml unittest discover -s tests - 58/58 OK
  - следующий шаг: независимое ревью любым агентом, кроме меня; тяжёлый acceptance-прогон не повторял - правка только пустая строка в блоке импортов, семантика не меняется
