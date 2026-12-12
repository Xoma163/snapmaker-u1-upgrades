# Резервные копии

[Snapmaker U1](../README.md) / Резервные копии

## Оглавление

- [Создать копию](#create)
- [Проверить результат](#verify)
- [Повторить прерванную выгрузку](#resume)
- [Отдельная копия OpenRFID](#openrfid)
- [Восстановить один конфиг](#restore)
- [Сохранённые копии](#archive)

[backup_printer_via_moonraker.py](../scripts/backup_printer_via_moonraker.py) скачивает доступные файлы и данные Moonraker по HTTP без SSH. Это не образ системы: восстановить прошивку из такого бэкапа нельзя.

<a id="create"></a>
## Создать копию

Нужны Python и доступ к принтеру по локальной сети. Команды запускаю из корня репозитория. Вместо `printer.local` указываю адрес принтера.

```bash
python scripts/backup_printer_via_moonraker.py --base-url http://printer.local
```

Каждый запуск создаёт каталог `data/backup/ГГГГ-ММ-ДД_ЧЧ-ММ-СС/`. Весь `data/` исключён из Git.

- `files/` — доступные файлы принтера, кроме содержимого флешки. Конфиги и калибровки лежат в `files/config/`.
- `database/` — JSON-экспорт доступных разделов базы Moonraker.
- `metadata/` — состояние принтера, загруженные настройки, история печати и настройки камер.
- `manifest.json` — список файлов, размеры, SHA-256 и ошибки выгрузки.

<a id="verify"></a>
## Проверить результат

В конце скрипт перечитывает файлы и сверяет SHA-256. При успешной выгрузке `saved` больше нуля, а `errors` и `hash_failures` пусты. Для копии конфигов отдельно проверяю наличие `files/config/printer.cfg` и каталога `files/config/snapmaker/`.

<a id="resume"></a>
## Повторить прерванную выгрузку

В `--destination` указываю каталог незавершённой копии. Например:

```bash
python scripts/backup_printer_via_moonraker.py --base-url http://printer.local --destination data/backup/2026-12-12_10-30-00 --resume
```

`--resume` повторно скачивает файлы в тот же каталог и перезаписывает совпадающие имена. Уже скачанные файлы не пропускает.

<a id="openrfid"></a>
## Отдельная копия OpenRFID

Ключи и шаблон передачи производителя лежат в `extended/openrfid_user.cfg`. Для копии только этого файла SSH не нужен:

1. В Fluidd открыть **Конфигурация → extended**.
2. В меню `openrfid_user.cfg` выбрать **Скачать**. Сохранить в `data/backup/openrfid/ГГГГ-ММ-ДД_ЧЧ-ММ-СС/` под исходным именем.
3. Проверить, что файл не пустой и содержит секции `[bambu_lab_tag_processor]`, `[creality_tag_processor]` и `[webhook_exporter success_exporter]`.

При полном HTTP-бэкапе этот же файл искать в `files/config/extended/openrfid_user.cfg`. Файл содержит ключи в открытом виде. Храню его вне Git, не в `config/current/`.

<a id="restore"></a>
## Восстановить один конфиг

1. Дождаться окончания печати. В Fluidd открыть **Конфигурация** и скачать текущий файл для отката в отдельную папку.
2. В HTTP-копии найти нужный файл под `files/config/`. Сверить его SHA-256 с `manifest.json` и сравнить с текущей версией. Для отдельной копии OpenRFID использовать `SHA256SUMS`, если он есть.
3. В Fluidd заменить только выбранный файл по тому же относительному пути. Например, `files/config/extended/klipper/91_custom_z_offset.cfg` восстановить в `extended/klipper/91_custom_z_offset.cfg`.
4. Для CFG Klipper выполнить `RESTART`, дождаться `ready` и проверить настройку. При ошибке вернуть скачанную версию и повторить `RESTART`.

<a id="archive"></a>
## Сохранённые копии

В `data/backup/`:

- `2026-11-11_17-34-48/` — штатная прошивка `1.4.1`, 79 файлов.
- `paxx12/` — сразу после установки Extended, до любых изменений настроек. 113 файлов.
- `fluidd-tools-20261205/fluidd.cfg.original` — до отключения T8–T31.
- `openrfid/2026-12-12_16-19-40/` — настроенный OpenRFID. SHA-256 совпал при повторной загрузке.
