# snapmaker-u1-upgrades

Klipper configs, mods, and upgrade notes for the Snapmaker U1.

## О репозитории

Здесь я храню конфиги своего Snapmaker U1, заметки по доработкам и результаты тестов печати.
Отдельно собираю измерения вибраций и ссылки на модели и комплектующие.

## Что используется

- Принтер: Snapmaker U1
- Прошивка: [Snapmaker U1 Extended Firmware](https://snapmakeru1-extended-firmware.pages.dev/)

## Структура репозитория

- [`config/default`](config/default/) — исходные конфиги моего принтера после калибровки
- [`config/current`](config/current/) — локальные копии моих настроек, которые могут отличаться от загруженных на принтер
- [`orca-configs`](orca-configs/) — сохранённые профили Snapmaker U1 из OrcaSlicer
- [`scripts`](scripts/) — резервное копирование, запись видео, сравнение профилей OrcaSlicer и [обновление локальной Wiki](scripts/wiki/update.py)
- [`docs`](docs/) — заметки, графики и результаты измерений
- `data/` — локальные данные вне Git: копии (`backup/`), записи и замеры (`output/`), исследования (`studies/`) и справочник Snapmaker (`wiki/`)

## Документация

- [Устранение неисправностей](docs/troubleshooting.md) — ответы по симптомам: что проверить и что помогло.
- [Прошивки](docs/firmware.md) — версии, установка Extended и доступ по SSH.
- [Резервные копии](docs/backups.md) — как сохранить данные принтера и проверить копию.
- [Конфиги принтера](docs/config.md) — Klipper, Fluidd и OpenRFID.
- [OrcaSlicer](docs/orcaslicer.md) — отличия моих профилей от базовых настроек.
- [Камера и запись печати](docs/camera.md) — видеопотоки, снимки и запись на компьютере.
- [Калибровка принтера](docs/calibration.md) — первый слой, сетка стола, головы и Input Shaper.
- [TEMP: Вибрация и шум](docs/vibrations.md) — замеры каретки, проверка пружин и тесты на разных скоростях.
- [Модификации](docs/hardware.md) — печатные модели и покупные детали.
- [История](CHANGELOG.md) — что и когда изменилось.
- [ToDo](docs/roadmap.md) — что осталось проверить и доработать.
- [Обслуживание](docs/maintenance.md) — ремни, контакты голов и направляющие.
