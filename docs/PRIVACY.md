# Політика конфіденційності / Privacy policy: «Світло-Планер» (робоча назва)

> Версія 4 від 6 грудня 2026 (antigravity-v8n4: опціональний вхід через Google через Firebase Auth і Cloud Firestore для синхронізації пристроїв та черги без передачі адреси; попередні версії: claude-j2f6). Документ описує, як застосунок працює насправді.
> Те, чого в застосунку ще немає, позначено «(ще не працює)». Перед кожним релізом звіряємо з кодом.
> Короткий текст екрана «Про дані» в застосунку має казати те саме, що цей документ.

---

## Українська

### Коротко

- Реєстрація не обов'язкова: без входу ми не просимо ім'я, номер телефону, email чи геолокацію, і все працює локально.
- За бажанням ви можете увійти через Google, щоб синхронізувати список пристроїв, чергу й налаштування між своїми пристроями. Адреса будинку та фото пристроїв у хмару ніколи не передаються.
- Без входу ваші пристрої, їхній заряд та історія заряду зберігаються лише на вашому телефоні або в браузері.
- Щоб показати графік, на сервер застосунку передаються регіон, оператор і номер черги.
- Фото пристроїв розпізнаються на вашому пристрої. На наш сервер фото потрапляє, лише якщо ви самі натиснете
  «Розпізнати на сервері», і там не зберігається.
- Аналітики, реклами й продажу даних немає.

### Що зберігається на вашому пристрої

- Регіон, оператор мережі й черга (група) відключень.
- Якщо ви шукали чергу за адресою: ідентифікатор будинку від оператора і підпис адреси, щоб показати його вам.
- Ваші пристрої: тип, назва, ємність, поточний заряд, що від чого живиться, наскільки пристрій важливий.
- Історія заряду, яку ви вносили або фотографували. З неї застосунок уточнює прогноз саме для ваших пристроїв.
- Останній отриманий графік, план і позначки «зроблено», щоб усе працювало без інтернету.
- Графік, який ви ввели вручну.
- Випадковий псевдонім для відміток «світла немає / світло є» і ваша остання відмітка (вона діє 3 години).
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
- **Відмітки «світла немає / світло є».** Лише коли ви самі натискаєте «Світло зникло зараз» або «Світло
  з'явилося»: регіон, черга, стан і випадковий псевдонім пристрою, щоб відсіювати повтори та спам. Окремі
  відмітки не публікуються, показуємо лише підсумок по черзі. Сирі відмітки сервер зберігає не довше 24 годин.
  Самі по собі відмітки не дають статусу «підтверджено» і не надсилають сповіщень. Ваша відмітка одразу
  змінює лише ваш власний план.
- **Розпізнавання фото на сервері** (лише після вашого натискання «Розпізнати на сервері», щоразу окремо).
  Фото надсилається на наш сервер, обробляється в пам'яті запиту і не записується ні на диск, ні в журнали.
  У відповідь приходить лише тип пристрою або рівень заряду.
- **IP-адреса.** Будь-який сервер бачить IP-адресу з'єднання. Наш сервер не записує її в журнали.

### Хто ще бачить частину даних

Без цих служб окремі функції не працюють:

- **Доставка push-сповіщень у застосунку:** Expo Push Service, Google Firebase Cloud Messaging (Android),
  Apple Push Notification service (iOS). Вони бачать токен доставки і текст сповіщення, наприклад «Графік на
  сьогодні для черги 3.1 змінено: відключення 16:00–20:00 замість 18:00–22:00».
- **Доставка push-сповіщень у вебверсії:** служба сповіщень вашого браузера (Google, Mozilla, Apple,
  Microsoft). Вона бачить лише адресу доставки: текст сповіщення зашифрований ключами вашого браузера.
- **YASNO:** запити пошуку за адресою, якщо ви ним користуєтеся.
- **Google Firebase (Firebase Authentication та Cloud Firestore, лише якщо ви самі увійшли через Google):**
  зберігає ідентифікатор вашого облікового запису Google (UID, email, ім'я для відображення) та один ваш документ
  синхронізації (список пристроїв, регіон, оператор, черга, мова, тема, за скільки хвилин попереджати). Доступ до
  документа має лише ваш обліковий запис (`request.auth.uid == uid`). Адреса будинку, ідентифікатор будинку та фото
  пристроїв туди не передаються.
- **Хостинг сервера:** обробляє запити до нашого сервера (Render для API, Cloudflare Pages для вебверсії).

Ми не продаємо й не передаємо дані з іншою метою, не використовуємо рекламні ідентифікатори, не збираємо
контакти, список застосунків чи історію браузера.

### Фото

- Фото пристрою або індикатора заряду розпізнається на вашому пристрої, якщо модель для цього є на пристрої.
- Поки відкритий екран результату, фото тримається в пам'яті застосунку, щоб ви могли надіслати його на сервер.
  Коли ви залишаєте цей екран або фотографуєте ще раз, фото видаляється.
- На наш сервер фото потрапляє лише після вашого натискання «Розпізнати на сервері», щоразу окремо. Поруч із
  кнопкою написано, що відбудеться з фото. Сервер обробляє фото в пам'яті і не зберігає його.
- Якщо заряд видно не чітко, застосунок питає вас («Вкажіть заряд»), а не вгадує.

### Як видалити дані

- **Налаштування → «Видалити всі дані».** Видаляються пристрої, історія заряду, кеш графіка, ручні графіки,
  позначки, псевдонім для відміток і ваша остання відмітка, обрані регіон і черга, заплановані нагадування,
  підписка на push видаляється з сервера, а якщо ви увійшли через Google, видаляється ваш документ синхронізації
  в Cloud Firestore і виконується вихід з акаунту.
- Якщо просто натиснути «Вийти» в блоці синхронізації, локальні дані залишаться на пристрої.
- У вебверсії можна також очистити дані сайту в налаштуваннях браузера.
- Якщо видалити застосунок, усі дані на пристрої буде видалено.

### Контакт

Питання щодо приватності: розділ Issues публічного репозиторію проєкту (посилання додамо після публікації).

---

## English

### Short version

- Sign-in is optional: without signing in, we do not ask for your name, phone number, email or location, and everything works locally.
- Optionally, you can sign in with Google to sync your device list, queue and preferences across your own devices. Your street address and device photos are never uploaded to the cloud.
- Without sign-in, your devices, their charge and charge history stay only on your phone or in your browser.
- To show the schedule, the app server receives your region, grid operator and queue number.
- Photos of devices are recognized on your device. A photo reaches our server only if you tap "Recognize on
  the server" yourself, and it is not stored there.
- No analytics, no ads, no selling of data.

### What is stored on your device

- Region, grid operator and outage queue (group).
- If you looked up your queue by address: the operator's building identifier and an address label to show it to you.
- Your devices: type, name, capacity, current charge, what powers what, how important each device is.
- Charge history you entered or photographed. The app uses it to make forecasts fit your own devices.
- The last received schedule, the plan and "done" marks, so everything works offline.
- A schedule you entered by hand.
- A random pseudonym for "power off / power on" reports and your last report (it counts for 3 hours).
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
- **"Power off / power on" reports.** Only when you tap "Power went out now" or "Power is back" yourself:
  region, queue, state and a random device pseudonym to filter out repeats and spam. Single reports are never
  published, only a per-queue summary. The server keeps raw reports for no longer than 24 hours. Reports alone
  never mark an outage as confirmed and never trigger notifications. Your report changes only your own plan.
- **Photo recognition on the server** (only after you tap "Recognize on the server", each time). The photo is
  sent to our server, processed in the request's memory and never written to disk or to logs. Only the device
  type or the charge level comes back.
- **IP address.** Every server sees the IP address of a connection. Our server does not write it to logs.

### Who else sees some of the data

Some features cannot work without these services:

- **Push delivery in the app:** Expo Push Service, Google Firebase Cloud Messaging (Android), Apple Push
  Notification service (iOS). They see the delivery token and the notification text, for example "The schedule
  for today for queue 3.1 has changed: outage 16:00–20:00 instead of 18:00–22:00".
- **Push delivery on the web:** your browser's push service (Google, Mozilla, Apple, Microsoft). It sees only
  the delivery address: the notification text is encrypted with your browser's keys.
- **YASNO:** address lookup requests, if you use the lookup.
- **Google Firebase (Firebase Authentication and Cloud Firestore, only if you choose to sign in with Google):**
  stores your Google account identifier (UID, email, display name) and one per-user sync document (device list,
  region, operator, queue, language, theme, reminder lead time). Only your signed-in account can read or write
  this document (`request.auth.uid == uid`). Street address, operator building ID and device photos are never sent.
- **Server hosting:** processes requests to our server (Render for the API, Cloudflare Pages for the web app).

We do not sell data or share it for any other purpose, use no advertising identifiers, and do not collect
contacts, installed apps or browser history.

### Photos

- A photo of a device or its charge indicator is recognized on your device, where the model for it is available.
- While the result screen is open, the photo stays in the app's memory so you can send it to the server. When
  you leave that screen or take another photo, it is deleted.
- A photo reaches our server only after you tap "Recognize on the server", each time. The line next to the
  button says what happens to the photo. The server processes it in memory and does not keep it.
- If the charge is not clearly visible, the app asks you ("Enter the charge") instead of guessing.

### How to delete your data

- **Settings → "Delete all data".** Removes devices, charge history, schedule cache, hand-entered schedules,
  marks, the report pseudonym and your last report, the chosen region and queue, scheduled reminders, deletes the
  push subscription from the server, and if signed in with Google deletes your Cloud Firestore sync document and
  signs you out.
- Tapping "Sign out" alone keeps your local data on the device.
- In the web version you can also clear the site data in your browser settings.
- Uninstalling the app deletes all data on the device.

### Contact

Privacy questions: the Issues section of the project's public repository (link to be added after publication).
