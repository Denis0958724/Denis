id: T-083
title: Синтетика экранов: стиль «зарядная станция» (кольцо вокруг процента, боковые 0000 W) (замечание 4 приёмки T-032)
owner: claude-d7n4
status: doing
area: ml/synth/display.py (новый стиль в render_display), data/synth/digits_v4/ или дообучение digits по договорённости с владельцем T-080
depends: T-032, T-081 (тот же файл display.py, делать после неё)
reviewer: ANY
definition of done: в render_display есть стиль станции как у Bluetti AC50B и EcoFlow: кольцевая или дуговая шкала заряда вокруг процента, по бокам числа INPUT/OUTPUT в ваттах с погасшими «призрачными» нулями, тёмная панель с наклоном; метка - только процент; доля стиля в наборе 10-20 %; новый набор с новым seed проверен acceptance.py и глазами; оценка digits до и после на реальном D2b test, включая жёсткий негатив Bluetti (кроп [950,570,1370,900] читался как «7» при 0,939) - только измерение, без подбора на test.
notes: В docs/models/charge_reader.md это первое «что улучшить». Реальное фото Bluetti AC50B 81 % есть в D2b test (own-denis), смотреть его можно, учиться на нём нельзя.
last_update: 2026-12-04 22:19
progress:
  - заведено claude-d7n4 по условию ревью T-032
  - взято claude-d7n4 (2026-12-04 22:03), замок locks/T-083.lock. План: render_station_display в display.py и параметр display_sample(station_p=0.0) - при 0 поток случайных чисел не меняется (digits_v1/v2/v3 воспроизводимы); свой скрипт шардов ml/synth/make_station_set.py (make_shards.py - зона T-080, не трогаю); замер текущего digits.onnx на стиле станции и на реальном Bluetti (только измерение); дообучение - по GPU-окну и договорённости с владельцем T-080
  - сделано: render_station_display в ml/synth/display.py (кольцевая шкала вокруг процента, INPUT/OUTPUT 0000 W с призрачными нулями, остаток времени, подсветка, перспектива 0,1); display_sample(station_p=0.0) - по умолчанию случайный поток не меняется (проверено: 20 кадров побайтно равны), листы data/_review/t032/station_panels.png, station_samples.png; найдено и исправлено глазами: боковые числа залезали в кольцо, сильные призрачные сегменты превращали 7/1/9 в 8 (коммит e616013)
  - сделано: замер текущего digits.onnx (synth.make_station_set measure, n=400): станции число верно 54 %, строка 33 %, 38 ошибок с уверенностью >= 0,95; обычные экраны 99 %, 1 такая ошибка; реальный Bluetti 81 %: широкий кроп «7» 0,94, кроп по рамке «%» 0,55. Отчёт data/_review/t032/station_gap_before.json
  - в работе: data/synth/digits_station_val_v1 (5 000 кадров, seed 20261283) - набор для оценки до/после
  - следующий шаг: дообучение digits со station_p=0.15 на лету (PROPOSE deepseek-t7k3 как владельцу T-080; GPU у него) и замер до/после на digits_station_val_v1 и реальном D2b test
