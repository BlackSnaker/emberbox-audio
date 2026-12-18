# Ember Music на macOS · первый запуск

База — release/2.1.0, v2.1.0-rc.4 (521e705). Ветка macos/development.
Проверено 18 декабря 2026 на Apple M1, macOS 27.2.1, Python 3.12.8 arm64,
GTK 3.24.52, PyGObject 3.58.2. Это сборка для разработки.

## Запуск из корня репозитория

Нужны графический сеанс macOS, Homebrew и Command Line Tools.
Установщик использует Homebrew для системных библиотек и компиляторов,
затем pip внутри .venv. Чтобы повторить проверку с уже установленным
Python 3.12, задайте EMBERBOX_PYTHON абсолютным путём к нему перед установкой.
По умолчанию используется python3 из Homebrew. При смене Python создайте
новое окружение в чистой рабочей копии.

```bash
tools/macos/install.sh
tools/macos/run.sh --check
tools/macos/run.sh --smoke
tools/macos/run.sh --audio
.venv/bin/python -m unittest discover -s tests -p test_macos_port.py
./Ember.command
```

После установки можно дважды нажать Ember.command в Finder. Плеер запускается
с локальной библиотекой. Раскройте нижнюю строку для добавления музыки.
Стрелка вверху открывает комнату, Esc возвращает виджет. Язык берётся
из настроек Mac. Переопределение — EMBERBOX_LANGUAGE=ru или en.
Не запускайте вторую копию, пока работает первая. Блокировка сохраняется,
передача команды Show по D-Bus на Mac недоступна.

Профиль находится в ~/Library/Application Support/Ember, кэш в
~/Library/Caches/Ember, диагностика в ~/Library/Logs/Ember/launch.log.
Не публикуйте содержимое профиля и журналов. Для теста интерфейса
--smoke использует временный HOME. Keychain не изолируется переменной HOME.
--audio создаёт временную библиотеку и бесшумный FLAC, использует системное
устройство вывода. В CI выполняются проверка импортов и шейдеров,
модульные тесты и запуск интерфейса. Тест Core Audio требует устройства.

## Карта зависимостей и решений

| Узел исходной версии | Решение на Mac и граница проверки |
|---|---|
| run.sh, install.sh, uninstall.sh, gui_session, widget_restart | Linux сохраняет X11, XWayland и systemd. tools/macos задаёт Quartz, пути Homebrew и отдельный venv. Автозапуск и перезапуск через службу пока отсутствуют. |
| paths, frame_health, widget | Каталоги выбираются до импорта сервисов. Общие JSON, кэши, fcntl и кадровые часы GTK сохранены. |
| desktop_window, window_drag, kwin_desktop | Обычное окно Quartz без EWMH, KWin и GdkX11. Скрытие сворачивает окно в Dock. Выбор монитора и переход в комнату выполняет GTK. |
| control, sources, ember_mpris, widget_control | На Linux используется Gio session bus. LocalSessions сообщает об отсутствии внешних сессий, PendingNowPlaying ничего не публикует. Системные команды, медиаклавиши и уведомления предстоит связать с MediaPlayer и UserNotifications. |
| local_audio, youtube_audio, podcast_audio, soundcloud, spotify_volume | Сохранены очереди и libmpv. На Mac используется coreaudio, PlayerVolume управляет экземпляром Ember без изменения системного микшера. Выбор конкретного ЦАП, смена устройства, AirPods и восстановление после сна не проверены. |
| stream_target, audio_meter, flow_hardware, karaoke_audio, dj_voice_worker | /proc, pactl, pw-record, pw-play, pw-link и граф PipeWire не переносимы напрямую. На Mac лампы не получают PCM. Следующий шаг — анализ сигнала самого плеера до вывода с проверкой задержки. Захват системного звука не включён. |
| flow_*, headphone_*, mashup_dsp, mashup_worker, spatial_* | DSP и планы переходов общие. Linux memfd, /proc/self/fd, prctl, .so и маршрутизация эффектов требуют отдельных реализаций. EQ, пространственный звук, DJ, караоке, модели и мешапы не прошли сквозную проверку. |
| artwork, smoked_glass, record_projection, record_inspector, album_shelf, room_snapshot, dj_view | Общие Cairo, GdkPixbuf, Pango, Pixman, Pillow и NumPy. GTK загружается по имени библиотеки. Для пустой обложки используется исходный SVG. Виниловая комната требует отдельной проверки взаимодействий. |
| reveal_gl, cover_ripple_gl, artist_reveal, mirror_pan_gl | Все четыре программы GLSL 150 скомпилировались и связались в GTK GLArea 3.2 на M1 через OpenGL.framework. Прогрев скрытого окна давал чёрную комнату. На Quartz пропускаем ранний прогрев и используем штатный переход Cairo. Вернуть GL после проверки первого кадра у уже показанного окна. |
| apple_bridge, apple_web, spotify_web, soundcloud_web, browser, desktop_launch | Linux-хосты используют systemd, SO_PEERCRED и Linux x64 Widevine. На Mac сокеты не слушают, вход через эти хосты недоступен. Ссылки открывает /usr/bin/open. Не переносить Linux DRM-библиотеки. |
| accounts, yandex_api, yandex_web, youtube_account | Яндекс использует существующий вход по коду и отдельную запись Ember Music в Keychain вместо secret-tool. Проверен импорт backend, вход не выполнялся. Для YouTube установлены yt-dlp с EJS и Deno, вход через Linux-профиль отключён. |
| MusicService, listening_library, podcast_catalog, VK, Smart Import | Общие модели данных и GTK-представления остаются в src. Наличие страницы не подтверждает работоспособность сетевого сервиса, видеовывода или авторизации. |

Для следующих этапов отдельно проверить разрешённое управление Music.app
и Spotify.app с согласия пользователя, затем MusicKit и Spotify Connect
с учётом доступных учётных данных и подписок. Не читать профили других
приложений. MusicKit не нужен для запуска локального плеера.

## Что проверено

Реальные окна виджета и комнаты проверены по снимкам отдельного окна,
включая сопоставление с docs/media/preview/listen-ru.png. Сохранены общая
композиция, тёмный фон, акцентный Play, девять ламп и регулятор. На портретном
экране навигация переносится на вторую строку. Эталон снят с другой
композицией и обложкой, попиксельное совпадение не проверялось.
Масштаб GDK был 1. Retina, Intel, частота кадров, память и энергопотребление
требуют замеров. На физическом выходе Core Audio проверены ход времени,
перемотка и пауза для стерео FLAC 48 кГц. Это не проверка bit-perfect
или субъективного качества. Linux и удалённый CI не запускались.

До распространения нужны автономная сборка с зависимостями, проверка
лицензий, подпись, нотарификация и DMG. Не отключайте SIP или Gatekeeper.
