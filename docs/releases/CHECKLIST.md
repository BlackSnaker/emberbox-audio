# Emberbox Audio 1.0 release checklist

[Русский ↓](#русский)

- [ ] Review the release-candidate reports. Close or fix reproducible blockers for installation, playback and upgrades.
- [ ] Install from the release archive on GNOME and KDE. Upgrade a candidate installation and check the library, settings and shortcuts.
- [ ] Check signed-in playback on the supported services. For Apple Music, play a complete album and exercise pause, return to the turntable and playback recovery. Check the decoded quality badge on an Atmos or Lossless track.
- [ ] Finalize the English and Russian README announcements and [release notes](1.0.0.md). Set `VERSION` to `1.0.0`.
- [ ] When the maintainers approve 1.0, push the exact release commit to `main` and push the annotated tag `v1.0.0`. The tagged Checks run publishes the Linux archives only after all jobs pass.
- [ ] Verify the stable release page, download both archives and run `sha256sum -c SHA256SUMS.txt`. Confirm `BUILD-INFO.txt` names the tagged commit.

For another candidate, use the next `1.0.0-rc.N` version and matching `docs/releases/<version>.md` notes. Tags ending in `-rc.N` publish as GitHub pre-releases.

<a id="русский"></a>

## Чек-лист выпуска 1.0

- [ ] Разобрать отзывы о кандидате. Исправить воспроизводимые ошибки, которые мешают установке, обновлению и прослушиванию.
- [ ] Установить Ember из архива на GNOME и KDE. Обновить кандидата и проверить медиатеку, настройки и ярлыки.
- [ ] Проверить вход и воспроизведение в поддерживаемых сервисах. В Apple Music прослушать альбом целиком, проверить паузу, возвращение в комнату и восстановление звука. Сверить плашку качества с реальным форматом Atmos или Lossless.
- [ ] Обновить обе главные страницы и [описание релиза](1.0.0.md). Установить `VERSION` равным `1.0.0`.
- [ ] После решения о выпуске отправить коммит в `main` и поставить аннотированный тег `v1.0.0`. GitHub Actions опубликует архивы Linux после прохождения всех проверок.
- [ ] Скачать оба архива со страницы стабильного релиза и выполнить `sha256sum -c SHA256SUMS.txt`. Сверить коммит в `BUILD-INFO.txt` с тегом.

Для следующего кандидата обновите `1.0.0-rc.N` и соответствующие заметки в `docs/releases/<версия>.md`. Теги с окончанием `-rc.N` публикуются как предварительные версии.
