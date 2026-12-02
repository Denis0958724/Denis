# Політика конфіденційності / Privacy policy — «Світло-Планер» (робоча назва)

> Статус: чернетка за планом проєкту. Перед кожним релізом звіряємо з реальною поведінкою застосунку. Розділ «Що ми робимо зараз» оновлюємо разом із кодом. Текст у застосунку (екран «Про дані») береться з цього файлу.

Цей документ написано простою мовою: що зберігається, де і навіщо.

---

## Українська

### Коротко

- Застосунок не просить ім'я, номер телефону, email або геолокацію.
- Адреса або черга зберігаються на вашому пристрої. На сервер передається лише номер черги та регіон, щоб отримати графік.
- Ваші пристрої, їхній заряд та історія заряду зберігаються тільки на вашому телефоні або в браузері. Персональні дані не покидають пристрій.
- Аналітики третіх сторін немає. Реклами немає.

### Що зберігається на пристрої

- Обраний регіон і черга (група) відключень.
- Список ваших пристроїв: тип, назва, ємність, поточний заряд, що від них живиться.
- Історія заряду, яку ви вносили або фотографували. Її використовує локальна модель, щоб уточнювати прогноз.
- Кеш графіка, плану та налаштувань, щоб працювати без інтернету.
- Налаштування: мова, тема, за скільки хвилин попереджати.

### Що передається на сервер

- **Запити графіка.** Регіон і номер черги. Сервер віддає графік для цієї черги. Адреса не передається.
- **Push-сповіщення про зміну графіка.** Сервер надсилає повідомлення на ваш пристрій. Для цього зберігається токен пристрою (технічний ідентифікатор для доставки). Він прив'язаний до черги, без імені й без номера телефону.
- **Анонімні відмітки «світло є / світла немає».** Передаються лише за вашою згодою, без ідентифікатора пристрою у відкритому вигляді, агреговано по черзі. Один голос не публікується. Порогове значення визначає сервер.
- Публічні дані з офіційних джерел (графіки, повідомлення обленерго, тривоги) сервер отримує сам. Вони не містять даних користувачів.

### Фото

- Фото пристроїв і графіків обробляються на вашому пристрої, коли це можливо.
- Якщо розпізнавання виконується на сервері, фото надсилається лише з вашого дозволу в момент запиту і не зберігається довше, ніж потрібно для відповіді. Це буде вказано в застосунку.

### Чого ми не робимо

- Не продаємо і не передаємо дані третім сторонам.
- Не використовуємо рекламні ідентифікатори.
- Не збираємо список встановлених застосунків, контакти, історію браузера.
- Не пишемо журнали з персональними даними.

### Як видалити дані

- Видалити пристрої та історію заряду можна в налаштуваннях застосунку.
- Видалити відмітки на сервері: після видалення застосунку або скидання налаштувань токен пристрою стає недійсним, сервер видаляє його протягом 30 днів (план; перевіряється при реалізації).
- Видалити застосунок означає видалити всі локальні дані.

### Контакт

Питання щодо приватності: [контакт буде додано перед публікацією; Денис вирішує].

---

## English

### Short version

- The app does not ask for your name, phone number, email, or location.
- Your address or queue stays on your device. The server only receives your region and queue number to return the schedule.
- Your devices, their charge, and charge history stay on your phone or in your browser. Personal data does not leave the device.
- There are no third-party analytics and no ads.

### What is stored on the device

- Selected region and outage queue (group).
- Your device list: type, name, capacity, current charge, what it powers.
- Charge history you entered or photographed. The on-device model uses it to refine forecasts.
- Cached schedule, plan, and settings, so the app works offline.
- Settings: language, theme, how many minutes before an outage to warn you.

### What is sent to the server

- **Schedule requests.** Region and queue number. The server returns the schedule for that queue. Your address is not sent.
- **Push notifications about schedule changes.** The server sends a message to your device. For this a device token is stored (a technical identifier for delivery). It is tied to a queue and contains no name and no phone number.
- **Anonymous "power on / power off" reports.** Sent only with your consent, without a device identifier in plain form, aggregated per queue. A single report is never published. The threshold is set on the server.
- Public data from official sources (schedules, utility messages, air alerts) is collected by the server itself. It contains no user data.

### Photos

- Photos of devices and schedules are processed on your device when possible.
- If recognition runs on the server, the photo is sent only with your permission at the moment of the request and is not kept longer than needed to return the answer. The app will show this.

### What we do not do

- We do not sell or share data with third parties.
- We do not use advertising identifiers.
- We do not collect the list of installed apps, contacts, or browser history.
- We do not write logs containing personal data.

### How to delete data

- You can delete devices and charge history in the app settings.
- Server-side: after you uninstall the app or reset settings, the device token becomes invalid and the server deletes it within 30 days (plan; to be verified during implementation).
- Uninstalling the app deletes all local data.

### Contact

Privacy questions: [contact to be added before publication; Denis decides].
