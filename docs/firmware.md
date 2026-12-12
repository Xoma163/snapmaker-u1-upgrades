# Прошивки

[Snapmaker U1](../README.md) / Прошивки

## Оглавление

- [Первая установка Extended](#install)
- [Панель управления и SSH](#ssh)

В исходном снимке — штатная прошивка `1.4.1`. Сейчас установлена [Snapmaker U1 Extended Firmware](https://snapmakeru1-extended-firmware.pages.dev/).

<a id="install"></a>
## Первая установка Extended

Для моего U1 выбран [релиз v2.0.0-paxx12-24](https://github.com/paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware/releases/tag/v2.0.0-paxx12-24). Данные образа из релиза:

- Файл: `U1_extended_2.0.0-paxx12-24_upgrade.bin`
- Размер: 253 893 376 байт
- SHA-256: `42dcf59e06ef0f6fab20745883322f24ddd3c1a09da07449b356dd9dab943070`

Порядок по [инструкции Extended](https://snapmakeru1-extended-firmware.pages.dev/install.html):

1. Сохранить настройки и калибровки принтера.
2. Скопировать BIN в корень флешки FAT32 и подключить её к принтеру.
3. На экране принтера открыть **Settings → About → Firmware Version → Local Update** и выбрать образ.

Extended заменяет образ системы. Удаление пользовательских CFG не возвращает штатную прошивку.

<a id="ssh"></a>
## Панель управления и SSH

Панель Extended открывается по адресу `http://<IP принтера>/firmware-config/`. Здесь включил SSH для диагностики и настройки OpenRFID.

На моём U1 файла `/oem/.debug` нет. При полной перезагрузке системные изменения в overlay сбрасываются. Перезапуск Klipper через `RESTART` не перезагружает систему.
