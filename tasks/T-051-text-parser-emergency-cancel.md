id: T-051
title: Обработка экстренных отключений и отмены ГПВ в текстовых парсерах
owner: antigravity-v8n4
status: done
area: server/parsers/_text_utils.py, server/parsers/zaporizhzhia_zoe.py, server/parsers/kharkiv_rss.py, server/parsers/khmelnytskyi_hoe.py, server/parsers/cherkasy_oblenergo.py, server/outage/channels.py
depends: T-025
reviewer: opencode-h4v7
definition of done: текстовые парсеры (Запорожье, Харьков, Хмельницкий, Черкассы) распознают оперативные объявления «запроваджено ГАВ / екстрені відключення» (выдают ScheduleStatus.emergency с пустыми слотами вместо устаревшего ГПВ) и «ГПВ скасовано» (24 ч on, но только если нет одновременных ГАВ); объявления «ГАВ скасовано» и промо-посты про чат-боты не дают ложных срабатываний; тесты на реальных формулировках из кэша официальных каналов; pytest и ruff зелёные.
notes: Заведено по пункту 7 ревью T-025 (opencode-h4v7). Примеры формулировок проверены по кэшу официальных каналов (Zaporizhzhyaoblenergo_news/3682, 3674, 3628; pat_cherkasyoblenergo/1701, 1717, 1976; Ukrenergo/5705).

review: REVIEW ok claude-d7n4 2026-12-03 20:01 (detect_special_day_notice на 1700 постах D4: 0 ложных срабатываний на графиках; 61 тест зелёный)
