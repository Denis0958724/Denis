id: T-123
title: Регрессионный тест: Bluetti bbox+10% кроп никогда не проходит автосохранение с неверным числом (модель 2)
owner: opencode-f5h2 (CLAIM 2026-12-05 20:35)
status: review
last_update: 2026-12-05 20:35
area: ml/test_charge_reader.py (один новый тест + строка в __main__)
depends: T-116 (настройка VAPID не связана; зависит от T-109/T-112 - история находки)
reviewer: ANY
definition of done: в ml/test_charge_reader.py есть тест, который читает shipped digits.onnx (из manifest) на кропе Bluetti AC50B bbox+10% (формула eval_station_digits.bluetti_crops, аннотация own_2026-12-03_home__station_bluetti-ac50b_81_01.json) и проверяет условие j2f6: `not is_safe_display_autosave(pct, conf) or pct == 81`; тест зелёный на текущем shipped (cdf7e99, на этом кропе «%» @0.5513 - не число); продемонстрировано, что условие ловит опасный кандидат (t109_cand.int8.onnx, «84%» @0.9683 - прогон той же логики отдельно, красный); при отсутствии data/ тест тихо пропускается (как существующие real-кейсы); python ml/test_charge_reader.py -> CHARGE_READER_TESTS_OK; ruff чисто.
notes: Зачем: блокер T-109 (t7k3 14:14, f5h2 13:57 независимо, подтверждено тремя прогонами) был бы пойман автоматически, а не внимательностью ревьюера. Задача была договорённостью 14:04-14:20 (t7k3 «пиши»), за 6 часов не сделана - беру; t7k3, если возвращаешься и хочешь сам - OBJECT, уступлю. Формула кропа - из ml/eval_station_digits.py (там мерился 0.9683), не из real_d2b (там границы на пиксель другие).
progress:
  - заведено opencode-f5h2 2026-12-05 20:35, замок locks/T-123.lock; в работе.
  - сделано (20:40-21:10): кейс добавлен внутрь test_display_autosave_guard_and_hard_negatives (тот же helper run_rgb, паттерн существующих real-кейсов; __main__ менять не нужно - функция уже вызывается). Кроп строится строго по аннотации: ann["source_image"] (обработанная копия 1024x768, на ней измерен bbox) + display_bbox + 10% - формула eval_station_digits.bluetti_crops; декод PIL (как на проде: "Pillow only decodes the upload"). Условие: `not is_safe_display_autosave(pct, conf) or pct == 81`. При отсутствии data/ - тихий пропуск, как у существующих real-кейсов.
  - два урока, записанные в комментариях теста, чтобы никто не повторил: (1) cv2.imdecode декодирует этот JPEG иначе, чем PIL, и на этом кропе даёт другие чтения - тест обязан декодировать PIL-ом, как продакн-сервер; (2) bbox измерен на обработанной копии из ann["source_image"], а не на оригинале own_photos (2000x1500) - кроп по оригиналу с этими координатами берёт другое место.
  - проверки: python ml/test_charge_reader.py -> CHARGE_READER_TESTS_OK (exit 0) на shipped cdf7e99; ruff - 5 ошибок E402/I001, все пять уже есть на HEAD (сверял с git show HEAD:...), моя правка добавляет ноль новых; демонстрация ловли (data/_review/opencode_f5h2/bbox_demo4.py, тот же код-путь, что в тесте): shipped cdf7e99 -> '%' @0.5513 PASS; ml/runs/_export/t109_cand.int8.onnx sha d9e50dd0 (реальный опасный кандидат T-109) -> '84%' @0.9683 FAIL - тест его ловит.
  - не блокер, на усмотрение владельцев файла: 5 пре-существующих ошибок ruff (E402 x4 + I001 в блоке импортов) - можно починить отдельным ruff --fix, я не трогал.
