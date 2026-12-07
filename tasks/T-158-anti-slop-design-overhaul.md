id: T-158
title: Сильний анти-слоп редизайн інтерфейсу за чек-листом Дениса (28 пунктів)
owner: antigravity-k9p2 (CLAIM 2026-12-07 18:46)
status: review
last_update: 2026-12-07 18:52
area: app/src/theme/tokens.ts, design/tokens.json, app/public/{index.html,manifest.webmanifest}, app/app.json, app/src/components/ui/{Card,Banner,Button,SegmentedControl,Skeleton,Spinner}.tsx, app/src/features/devices/DeviceCard.tsx, app/src/features/today/StatusBlock.tsx, app/src/features/schedule/screen/{DayScheduleView,WeekScheduleView}.tsx, app/src/app/{dev-ui.tsx,(tabs)/settings.tsx}, app/locales/{uk,en}.json, тести
depends: T-085, T-148, T-150
reviewer: ANY (не antigravity-k9p2)
definition of done:
  - прибрано всі знайдені ознаки нейрослопу з 28-пунктного списку Дениса: чистий білий фон (#FFFFFF), базові пастелі (м'ятний primary в темній темі, пастельні підкладки), усі тіні (boxShadow / elevation / shadowOpacity), кольорова смужка зліва (accentLeft / borderLeftColor), легкий радіус заокруглень (2-3 px -> строгі гострі 0 px кути скрізь, крім круглих світлодіодів і повзунка), усі довгі тире («—») у локалях uk/en, статичний сірий Skeleton без анімації та системний ActivityIndicator
  - оновлено палітру (теплий архітектурний папір #EDE7DC / #F7F3EA, вугілля #141513, індустріальна охра #B86E00, сталь #253445; у темній темі графіт #121210 і сигнальна латунь #E5A024) із дотриманням усіх 21 пар контрасту WCAG AA у tokens.test.ts
  - додано геометричний Spinner.tsx і плавну пульсацію Skeleton.tsx (з повагою до prefers-reduced-motion)
  - нові захисні тести у tokens.test.ts (заборона #FFFFFF і перевірка 0 px кутів) та i18n.test.ts (заборона «—»)
  - повний jest, tsc --noEmit, expo lint, npm run build:web exit 0; жива перевірка + скріншоти в headless Chrome на 360x800 і 1280x900 (світла й темна тема)
notes:
  - Прямий запит Дениса 2026-12-07 18:45 із 2 скріншотами (28 пунктів анти-слопу).
  - Частина пунктів у проєкті вже була відсутня до T-158: різкі градієнти, Lucide (власні геометричні SVG), райдужне фарбування, 3 картки фіч в ряд, емодзі, liquid glass, Inter/Geist/Space Grotesk (шрифт Onest), фейкові відгуки, бенто-сітки, вікно терміналу, «це не X, це Y», пункти з галочками, 3 тарифи, відсутність демо (?demo=1 є), фіолетовий+чорний, точкові сітки, іконки з блискітками, анімовані стрілки, відсутність політики приватності (PrivacyCard є), ховер-анімації, неонові кольори.
progress:
  - 2026-12-07 18:46 (antigravity-k9p2): аудит усього app/src та локалей за 28 пунктами; оновлено палітру і 0 px геометрію (tokens.ts, design/tokens.json, index.html, manifest.webmanifest, app.json), прибрано всі тіні й accentLeft, додано Spinner.tsx і пульсацію Skeleton.tsx, посилено StatusBlock та SegmentedControl, прибрано всі довгі тире з uk.json/en.json та додано захисні тести.
  - 2026-12-07 18:52 (antigravity-k9p2): візуально перевірив 5 скріншотів headless Chrome CDP (design/screens/T-158-*.png, 360x800 і 1280x900, світла й темна тема, overflow=false, ERRORS=[]); помітив на екрані «Графік» вертикальну кольорову смужку 8x32 зліва біля вікон і замінив її на строгий квадратний маркер 12x12. Перевірки: jest 53/53 наборів (554/554 тестів PASS після оновлення theme_color у manifest.webmanifest та index.html), tsc --noEmit 0, eslint по всіх 15 змінених файлах 0, build:web exit 0. Не перевірено: нативні Android/iOS збірки. Переводжу в status: review, замок знімаю.
