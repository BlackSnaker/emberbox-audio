# Local music · Локальная музыка

## Русский

В разработке, ветка `develop/0.x`. В стабильную 1.0.3 эта возможность не входит.

1. В меню источников выбери **Локальная музыка**.
2. Нажми **Файлы** для выбора нескольких записей или **Папка**, чтобы добавить музыку из папки и вложенных папок. Файлы остаются на своём месте: Ember сохраняет ссылки на них.
3. Нажми на песню для воспроизведения. Работают пауза, перемотка, предыдущая и следующая песня, очередь, избранное, качество звука и живые лампы. В полноэкранной коллекции есть поиск и альбомы; локальные альбомы доступны и в комнате.
4. В компактной медиатеке нажми на маленькую обложку песни. В полноэкранной коллекции используй кнопку картинки в строке трека. Выбери свою картинку JPEG, PNG или WebP либо одну из трёх фирменных обложек. Можно применить оформление ко всему локальному альбому и вернуть исходное изображение.

Поддерживаются MP3, FLAC, WAV, M4A, AAC, Ogg, Opus, AIFF, WMA, APE, ALAC и MKA при наличии соответствующего декодера libmpv. Файлы воспроизводятся встроенным движком без браузера, аккаунта, загрузки в сеть и промежуточного сжатия. Это не меняет качество исходной записи. EmberFlow для локальных файлов пока не включён.

FFprobe читает название, исполнителя, альбом, длительность и номера дисков/треков. Встроенная обложка извлекается через FFmpeg. Если её нет, Ember ищет `cover.jpg`, `folder.jpg`, `front.jpg`, `cover.png`, `folder.png` рядом с музыкой, затем использует фирменную обложку. Без FFprobe доступны имена файлов; длительность и формат уточняются при воспроизведении.

Медиатека и копии пользовательских картинок хранятся в `$XDG_CONFIG_HOME/emberbox-audio/local-music` (обычно `~/.config/emberbox-audio/local-music`). Исходные аудиофайлы и их теги не изменяются. Если перенести или удалить музыку, её нужно добавить заново из нового расположения. Каталог ограничен 10 000 файлами, импорт не создаёт дубликаты одного и того же пути. Альбомы группируются по папке и тегу альбома. Очередь сохраняет до 200 записей.

## English

Development feature on `develop/0.x`; not part of stable 1.0.3.

Choose **Local music** in the source picker, then use **Files** or **Folder** to import audio, including nested folders. Ember references files in place. Play songs with the existing transport, seek, queue, favourites, decoded-quality indicator and reactive tubes. Fullscreen collections include search and albums; local albums also appear in the Vinyl Room.

Click the small cover in the compact library, or the image action beside a fullscreen track, to select a JPEG, PNG or WebP image or one of three original Ember covers. Apply it to one song or its entire local album; restore the original whenever you like. Images are copied into Ember’s private library. Audio and embedded tags are never edited.

MP3, FLAC, WAV, M4A, AAC, Ogg, Opus, AIFF, WMA, APE, ALAC and MKA use available libmpv decoders with no browser, account, upload or intermediate compression. EmberFlow is not yet enabled for this source. FFprobe reads metadata; FFmpeg extracts embedded artwork. Adjacent `cover`/`folder` JPEG or PNG and `front.jpg` are fallback artwork. Without FFprobe, filenames are used and the decoder supplies playback details.

The catalogue and cover copies live under `$XDG_CONFIG_HOME/emberbox-audio/local-music`. Moved files must be reimported. Imports deduplicate resolved file paths; the catalogue limit is 10,000 files and queues retain up to 200 entries. Albums group by folder and album tag.
