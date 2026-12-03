# Політика конфіденційності / Privacy policy: «Світло-Планер» (робоча назва)

> Версія 2 від 3 грудня 2026 (claude-j2f6, за ревью T-044). Документ описує, як застосунок працює насправді.
> Те, чого в застосунку ще немає, позначено «(ще не працює)». Перед кожним релізом звіряємо з кодом.
> Короткий текст екрана «Про дані» в застосунку має казати те саме, що цей документ.

---

## Українська

### Коротко

- Ми не просимо ім'я, номер телефону, email чи геолокацію і не створюємо облікових записів.
- Ваші пристрої, їхній заряд та історія заряду зберігаються лише на вашому телефоні або в браузері.
- Щоб показати графік, на сервер застосунку передаються регіон, оператор і номер черги.
- Фото пристроїв обробляються на вашому пристрої й видаляються одразу після розпізнавання.
- Аналітики, реклами й продажу даних немає.

### Що зберігається на вашому пристрої

- Регіон, оператор мережі й черга (група) відключень.
- Якщо ви шукали чергу за адресою: ідентифікатор будинку від оператора і підпис адреси, щоб показати його вам.
- Ваші пристрої: тип, назва, ємність, поточний заряд, що від чого живиться, наскільки пристрій важливий.
- Історія заряду, яку ви вносили або фотографували. З неї застосунок уточнює прогноз саме для ваших пристроїв.
- Останній отриманий графік, план і позначки «зроблено», щоб усе працювало без інтернету.
- Налаштування: мова, тема, за скільки хвилин попереджати.

### Що передається на сервер застосунку

- **Графік.** Регіон, оператор і номер черги. Більше нічого.
- **Пошук черги за адресою** (лише якщо ви самі обрали цей спосіб і лише там, де оператор має такий пошук).
  Набрана назва вулиці, потім обрані вулиця й будинок передаються на наш сервер і далі до оператора (YASNO),
  щоб дізнатися чергу. Сервер ці запити не записує в журнали й не зберігає. Потім застосунок раз на добу
  перевіряє чергу лише за ідентифікатором будинку, бо в деяких містах черга будинку може змінюватися щодня.
  Без адреси завжди можна обрати чергу вручну.
- **Push-сповіщення про зміну графіка** (якщо ви їх увімкнули). Сервер зберігає технічний токен доставки,
  регіон, оператора, чергу, мову і за скільки хвилин попереджати. Токен не містить імені чи номера телефону.
  Коли ви вимикаєте сповіщення або видаляєте дані, підписка видаляється з сервера.
- **Відмітки «світла немає / світло є»** (ще не працює). Лише за вашою згодою: регіон, черга, стан і
  випадковий псевдонім пристрою, щоб відсіювати повтори та спам. Окремі відмітки не публікуються, показуємо
  лише підсумок по черзі. Сирі відмітки сервер зберігає не довше 24 годин. Самі по собі відмітки не дають
  статусу «підтверджено» і не надсилають сповіщень.
- **IP-адреса.** Будь-який сервер бачить IP-адресу з'єднання. Наш сервер не записує її в журнали.

### Хто ще бачить частину даних

Без цих служб окремі функції не працюють:

- **Доставка push-сповіщень у застосунку:** Expo Push Service, Google Firebase Cloud Messaging (Android),
  Apple Push Notification service (iOS). Вони бачать токен доставки і текст сповіщення, наприклад «Графік на
  сьогодні для черги 3.1 змінено: відключення 16:00–20:00 замість 18:00–22:00».
- **Доставка push-сповіщень у вебверсії:** служба сповіщень вашого браузера (Google, Mozilla, Apple,
  Microsoft). Вона бачить лише адресу доставки: текст сповіщення зашифрований ключами вашого браузера.
- **YASNO:** запити пошуку за адресою, якщо ви ним користуєтеся.
- **Хостинг сервера:** обробляє запити до нашого сервера. Назву хостингу додамо сюди, коли його оберемо.

Ми не продаємо й не передаємо дані з іншою метою, не використовуємо рекламні ідентифікатори, не збираємо
контакти, список застосунків чи історію браузера.

### Фото

- Фото пристрою або індикатора заряду розпізнається на вашому пристрої.
- Одразу після розпізнавання фото видаляється з пам'яті застосунку. Ми його нікуди не надсилаємо.
- Розпізнавання на сервері зараз не використовується. Якщо колись з'явиться, фото надсилатиметься лише після
  вашого явного дозволу щоразу, а цей документ буде оновлено заздалегідь.

### Як видалити дані

- **Налаштування → «Видалити всі дані».** Видаляються пристрої, історія заряду, кеш графіка, позначки,
  обрані регіон і черга, заплановані нагадування, а підписка на push видаляється з сервера.
- У вебверсії можна також очистити дані сайту в налаштуваннях браузера.
- Якщо видалити застосунок, усі дані на пристрої буде видалено.

### Контакт

Питання щодо приватності: розділ Issues публічного репозиторію проєкту (посилання додамо після публікації).

---

## English

### Short version

- We do not ask for your name, phone number, email or location and there are no accounts.
- Your devices, their charge and charge history stay on your phone or in your browser.
- To show the schedule, the app server receives your region, grid operator and queue number.
- Photos of devices are processed on your device and deleted right after recognition.
- No analytics, no ads, no selling of data.

### What is stored on your device

- Region, grid operator and outage queue (group).
- If you looked up your queue by address: the operator's building identifier and an address label to show it to you.
- Your devices: type, name, capacity, current charge, what powers what, how important each device is.
- Charge history you entered or photographed. The app uses it to make forecasts fit your own devices.
- The last received schedule, the plan and "done" marks, so everything works offline.
- Settings: language, theme, how many minutes before an outage to warn you.

### What is sent to the app server

- **Schedule.** Region, operator and queue number. Nothing else.
- **Queue lookup by address** (only if you choose it, and only where the operator offers such a lookup). The
  street name you type, then the street and building you pick, go to our server and on to the operator (YASNO)
  to find your queue. The server does not log or store these requests. Afterwards the app re-checks the queue
  once a day by the building identifier only, because in some cities a building's queue can change daily.
  You can always pick a queue by hand without an address.
- **Push notifications about schedule changes** (if you turn them on). The server keeps the delivery token,
  region, operator, queue, language and how many minutes before to warn you. The token contains no name or
  phone number. Turning notifications off or deleting your data removes the subscription from the server.
- **"Power off / power on" reports** (not available yet). Only with your consent: region, queue, state and a
  random device pseudonym to filter out repeats and spam. Single reports are never published, only a per-queue
  summary. The server keeps raw reports for no longer than 24 hours. Reports alone never mark an outage as
  confirmed and never trigger notifications.
- **IP address.** Every server sees the IP address of a connection. Our server does not write it to logs.

### Who else sees some of the data

Some features cannot work without these services:

- **Push delivery in the app:** Expo Push Service, Google Firebase Cloud Messaging (Android), Apple Push
  Notification service (iOS). They see the delivery token and the notification text, for example "The schedule
  for today for queue 3.1 has changed: outage 16:00–20:00 instead of 18:00–22:00".
- **Push delivery on the web:** your browser's push service (Google, Mozilla, Apple, Microsoft). It sees only
  the delivery address: the notification text is encrypted with your browser's keys.
- **YASNO:** address lookup requests, if you use the lookup.
- **Server hosting:** processes requests to our server. We will name the provider here once it is chosen.

We do not sell data or share it for any other purpose, use no advertising identifiers, and do not collect
contacts, installed apps or browser history.

### Photos

- A photo of a device or its charge indicator is recognized on your device.
- Right after recognition the photo is deleted from the app's storage. We do not send it anywhere.
- Server-side recognition is not used. If it is ever added, a photo will be sent only with your explicit
  permission each time, and this document will be updated first.

### How to delete your data

- **Settings → "Delete all data".** Removes devices, charge history, schedule cache, marks, the chosen region and
  queue, scheduled reminders, and deletes the push subscription from the server.
- In the web version you can also clear the site data in your browser settings.
- Uninstalling the app deletes all data on the device.

### Contact

Privacy questions: the Issues section of the project's public repository (link to be added after publication).
