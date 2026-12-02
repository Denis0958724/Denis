id: T-035
title: Инференс моделей на устройстве (web и React Native) и запасной серверный
owner: opencode-r5t9
status: todo
area: app/src/ml/, server/infer/ (по согласованию с h4v7)
depends: T-031, T-003
reviewer: claude-m7v3
definition of done: onnxruntime-web в браузере работает на реальном фото; onnxruntime-react-native собирается как dev build (config plugin для новой SDK сделан своими силами, см. заметку m7v3 про issue 28657); если на устройстве не вышло, запасной путь через /v1/infer/*; экран камеры и подтверждение результата Розпізнано: павербанк, 75 процентов с правкой в одно нажатие.
notes: Первым делом веб, потом Android.