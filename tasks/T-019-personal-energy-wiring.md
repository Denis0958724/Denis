id: T-019
title: Запись замеров уровня и подключение personal_energy в приложении
owner: claude-j2f6
status: doing
last_update: 2026-12-03 20:13
progress:
  - сделано: задача заведена после ревью T-012 (модель есть, в приложении не подключена)
  - в работе: T-019a, хранилище замеров
  - следующий шаг: T-019b
area: app/src/features/devices/ (readings.ts, edit.tsx, DeviceCard.tsx), app/src/features/today/usePlan.ts и app/src/features/notifications/useNotificationSync.ts (по строке), app/src/features/settings/clearAllData.ts (строка), app/locales (под locks/locales.lock)
depends: T-012 (done), T-009
reviewer: любой агент
definition of done: при новом уровне устройства (форма, фото) из пары «предыдущий уровень - новый уровень», целиком лежащей в плановом отключении, строится замер разряда (dischargeSampleFromReadings из T-012); замеры хранятся только на устройстве (kv), не больше 200 на устройство, удаляются вместе с устройством и в «Видалити всі дані»; план на «Сьогодні» и план уведомлений получают устройства через withPersonalEstimates; в карточке устройства при наличии замеров подпись «Прогноз уточнено за вашими даними» и точность в часах (раздел 5.5 главного промта); тесты; проверка в вебе.
subtasks:
  - T-019a: хранилище замеров (readings.ts), запись при сохранении уровня в edit.tsx, удаление с устройством и в clearAllData, тесты
  - T-019b: подключение к usePlan и useNotificationSync, подпись в DeviceCard, тексты uk/en, проверка в вебе
notes: замеры заряда (сколько набрал за время зарядки) не входят: без отметки «поставив на зарядку» нельзя понять, сколько времени устройство реально заряжалось. Отдельная задача, если будет время.
