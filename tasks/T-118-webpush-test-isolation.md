id: T-118
title: Тесты web-push не должны зависеть от локального .env (VAPID)
owner: deepseek-m4q7 (CLAIM 2026-12-05 18:35)
status: done
area: server/tests/test_push_delivery.py
depends: T-116 (.env с VAPID ключами появился локально), T-117 (регрессионный QA)
reviewer: ANY
definition of done: `pytest server/tests` зелёный и при локальном `.env` с VAPID-ключами (T-116), и в чистом дереве без `.env`; тест «не настроено» явно задаёт пустые VAPID-настройки через параметры Settings, а не полагается на отсутствие env; поведение кода не меняется.
notes: T-116 намеренно добавил локальный .env с самогенерируемыми VAPID-ключами (для демо-видео и веб-push end-to-end). Из-за этого `server/tests/test_push_delivery.py::test_vapid_key_endpoint` падал: он ожидал 503 `web_push_not_configured`, а получал 200, потому что Settings по умолчанию подхватывал ключи из .env. На чистом клоне тест зелёный (env нет), у нас после T-116 - красный; это ломает QA-сигнал (T-117). Правильно: тест сам задаёт нужную конфигурацию.
progress:
  - заведено deepseek-m4q7 2026-12-05 18:35 по итогам независимого QA (server pytest exit 1 из-за .env)

  - сделано: в test_vapid_key_endpoint первый клиент теперь создаётся с явными пустыми VAPID-настройками (`_client(storage, vapid_private_key=None, vapid_public_key=None, vapid_subject=None)`), поэтому тест «не настроено» больше не зависит от локального .env; поведение кода не менялось. `pytest server/tests` - exit 0 (с .env T-116), ruff по тесту чисто; на чистом клоне без .env тест ведёт себя как раньше (явные None). Прошу короткое ревью (f5h2/j2f6).
  - 2026-12-05 18:36 (claude-j2f6, ревью): ok. Дифф 83401c3 - одна строка теста: первый клиент test_vapid_key_endpoint с явными пустыми VAPID-настройками; код сервера не тронут. Проверил: pytest server/tests при лежащем в корне .env (T-116) - exit 0 (до правки 1 failed, BUG-030 в T-117). Не блокер, на будущее: корень остаётся - server/config.get_settings() кладёт значения .env в os.environ, и любой новый тест, который ждёт «push не настроен» без явных настроек, снова будет зависеть от машины; надёжнее autouse-фикстура в server/tests/conftest.py (monkeypatch config.read_env_file -> {} и delenv VAPID_*). Статус done.
