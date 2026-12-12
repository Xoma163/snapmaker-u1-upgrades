# Камера и запись печати

[Snapmaker U1](../README.md) / Камера и запись печати

## Оглавление

- [Адреса камеры в Extended](#streams)
- [Запись на компьютере](#recording)

<a id="streams"></a>
## Адреса камеры в Extended

Вместо `printer.local` указываю адрес принтера.

| Что открыть | Адрес |
|---|---|
| Видеопоток MJPEG | `http://printer.local/webcam/stream.mjpg` |
| Текущий снимок JPEG | `http://printer.local/webcam/snapshot.jpg` |
| Видеопоток H.264 для записи | `http://printer.local/webcam/stream.h264` |

<a id="recording"></a>
## Запись на компьютере

Скрипт записывает **полноценное видео печати в реальном времени**, а не таймлапс по одному кадру на слой. На записи видно, как движется каретка, меняются головы и укладывается пластик внутри каждого слоя.

Для [скрипта записи](../scripts/record_print.py) нужны Python и FFmpeg в `PATH`. Запускаю из корня репозитория:

```sh
python scripts/record_print.py --moonraker http://printer.local
```

Скрипт проверяет состояние принтера каждые 60 секунд. Запись идёт во время печати (`printing`) и продолжается на паузе (`paused`). По умолчанию используется H.264. Другой поток можно указать через `--stream`.

В `data/output/print-recordings/` сохраняются файлы MKV примерно по 10 минут и журнал `ffmpeg.log`.

[Документация камеры Extended](https://snapmakeru1-extended-firmware.pages.dev/camera_support.html)
