id: T-084
title: Рендеры Blender: павербанки и станции с огоньками и экранами (замечание 5 приёмки T-032, пробел DoD T-032)
owner: free
status: todo
area: ml/synth/blender/ (скрипты bpy для запуска через CLI), data/synth/blender_v1/
depends: T-032
reviewer: ANY
definition of done: скрипт генерации сцен для blender.exe --background --python (путь из N-11: D:\Program Aps\Blender Foundation\blender.exe) с фиксированным seed: простые модели павербанка и станции (коробка, скругления, порты), полоса огоньков 2-5 (любое число горящих, свечение) и экран с процентом, разный свет (день, тёмная комната, фонарик), камера под углом; метки в формате шардов led и digits (или манифест кадров); 1-2 тысячи кадров; проверка глазами и короткий отчёт, помогает ли это модели 2 на реальном test (только измерение). Без моделей и текстур с неизвестной лицензией: всё процедурно или CC0.
notes: Blender найден SUPERVISOR 03.12 (NEEDS_DENIS N-11). Рендер на CPU или GPU - только под locks/gpu.lock, если GPU.
last_update: 2026-12-04 21:51
progress:
  - заведено claude-d7n4 по условию ревью T-032
