# Конфиги принтера

[Snapmaker U1](../README.md) / Конфиги принтера

## Оглавление

- [Где лежат настройки](#paths)
- [Где хранятся результаты калибровок](#results)
- [Мои изменения в Klipper](#klipper)
- [Fluidd: кнопки T0–T7](#fluidd)
- [OpenRFID: чтение заводских меток](#openrfid)

<a id="paths"></a>
## Где лежат настройки

В [`config/default/`](../config/default/) — конфиги моего U1 после калибровки на штатной прошивке `1.4.1`.

В [`config/current/`](../config/current/) храню только свои изменения, а не полную копию конфигурации принтера.

<a id="results"></a>
## Где хранятся результаты калибровок

- `snapmaker/bed_mesh_default.json` — в исходном снимке здесь измеренная сетка 13×13. Сетка 5×5 в блоке `SAVE_CONFIG` файла `printer.cfg` не подтверждает, какая сетка активна.
- `snapmaker/extruder_base_position.json` — взаимные смещения сопел по XYZ. Координаты парковок хранятся отдельно в `persistent/extruder_config.json`.
- `snapmaker/input_shaper.json` — в исходном снимке MZV: X ≈ 56,4 Гц, Y ≈ 50,2 Гц. Это результаты моего экземпляра.

<a id="klipper"></a>
## Мои изменения в Klipper

Extended подключает [`extended/klipper/*.cfg`](../config/current/extended/klipper/) после базовых настроек. После сохранения CFG выполняю `RESTART` вне печати. Для этих файлов `SAVE_CONFIG` не нужен.

| Файл | Что меняет |
|---|---|
| [90_custom_z.cfg](../config/current/extended/klipper/90_custom_z.cfg) | Ограничивает ускорение Z до 100 мм/с². |
| [91_custom_z_offset.cfg](../config/current/extended/klipper/91_custom_z_offset.cfg) | Задаёт смещение датчика T0 для текстурированной PEI-пластины: −0,02 мм. |
| [92_custom_shaper_graphs.cfg](../config/current/extended/klipper/92_custom_shaper_graphs.cfg) | При калибровке Input Shaper сохраняет графики резонансов в PNG для сравнения осей X и Y. |
| [94_custom_noise_test.cfg](../config/current/extended/klipper/94_custom_noise_test.cfg) | Двигает каретку и записывает вибрации. Остановка цикла — `CUSTOM_NOISE_STOP`, серии — `CUSTOM_NOISE_SWEEP_STOP`. |
| [95_custom_filament.cfg](../config/current/extended/klipper/95_custom_filament.cfg) | Загружает и выгружает пластик для одной или всех голов. HEAD1–HEAD4 соответствуют T0–T3. |

<details>
<summary><strong>90 — как сохранить ограничение ускорения Z после выравнивания</strong></summary>

После подключения `90_custom_z.cfg` запустите выравнивание стола с экрана. Отдельно вводить команду не нужно: `bed_mesh.first_raise_tool_gcode` вызывает `CUSTOM_SHAKE_Z`. Макрос выполняет штатный `SHAKE_Z`, затем возвращает `max_z_accel` из конфига. Прямой вызов `SHAKE_Z` обходит обёртку.

</details>

<details>
<summary><strong>91 — как проверить первый слой на PEI</strong></summary>

Измените `z_offset` в `[inductance_coil extruder]` файла `91_custom_z_offset.cfg`. После `RESTART` выполните homing, заново постройте сетку и напечатайте однослойный квадрат. Если между линиями остаются просветы, проверьте зазор. Увеличение значения датчика приближает сопло к столу, уменьшение — отдаляет.

</details>

<details>
<summary><strong>92 — как сохранить графики X и Y</strong></summary>

После подключения `92_custom_shaper_graphs.cfg` на экране выберите **Settings → Device Calibration → Vibration Compensation → Start**. В Fluidd откройте **Файлы → `shaper_calibrate`** и скачайте два PNG с датой запуска.

</details>

<details>
<summary><strong>94 — как записать один проход по X или запустить цикл</strong></summary>

Вне печати освободите стол. В консоли Fluidd выполните `G28`, дождитесь окончания и запустите:

```gcode
CUSTOM_NOISE_CAPTURE_X SPEED=80 ACCEL=1000 NAME=x80
```

Каретка пройдёт по X туда и обратно. Путь к CSV в `/tmp` появится в консоли. Скопируйте файл до перезагрузки.

Для прослушивания без записи запустите `CUSTOM_NOISE_TEST PATH=X SPEED=80 ACCEL=1000`. Это непрерывный цикл. Для остановки введите `CUSTOM_NOISE_STOP`.

</details>

<details>
<summary><strong>95 — как заменить пластик во второй голове (T1)</strong></summary>

1. Вне печати и паузы выполните `FILAMENT_UNLOAD_HEAD2` в консоли Fluidd. Дождитесь окончания выгрузки.
2. Замените катушку и вставьте нить в автоподатчик второй головы.
3. Выполните `FILAMENT_LOAD_HEAD2` и дождитесь завершения подачи.

Для всех четырёх голов есть отдельные команды `FILAMENT_UNLOAD_ALL` и `FILAMENT_LOAD_ALL`.

</details>

<a id="fluidd"></a>
## Fluidd: кнопки T0–T7

В карточке **Tool** оставил восемь кнопок. В [патче fluidd.cfg](../config/current/fluidd-tools-t0-t7.patch) закомментированы секции `[gcode_macro T8]`–`[gcode_macro T31]`. Сами команды T8–T31 тоже отключены. Прямой вызов `SWITCH_OF_EXTENDED_EXTRUDER` не менялся.

<a id="openrfid"></a>
## OpenRFID: чтение заводских меток

В Extended выбран режим OpenRFID с сохранением производителя, без `force generic vendor`. Ключи добавлены в `/oem/printer_data/config/extended/openrfid_user.cfg`:

- `[bambu_lab_tag_processor]` — проверены PLA Lite (белая), PLA Matte (чёрная) и две PLA Basic (синяя и красная).
- `[creality_tag_processor]` — ключ сверил по SHA-256. На катушке Creality ещё не проверял.

Чтобы принтер передавал название `Bambu Lab` вместо `Bambu`, в секции `[webhook_exporter success_exporter]` переопределил `body_json_template`. Полный шаблон взял из `/usr/local/share/openrfid/extended/openrfid_u1_vendor.cfg`. Изменил только поле `VENDOR`:

```jinja2
"VENDOR": "{{ 'Bambu Lab' if filament.manufacturer == 'Bambu' else filament.manufacturer }}",
```

После сохранения вне печати перезапустил OpenRFID по SSH:

```sh
/etc/init.d/S99openrfid restart
```

В консоли Fluidd повторно прочитал метки командами `FILAMENT_DT_UPDATE CHANNEL=0` … `CHANNEL=3`. Все каналы передают `Bambu Lab` и исходные разновидности пластика.

При обновлении Extended нужно сверить полный шаблон с системным. [Документация OpenRFID](https://snapmakeru1-extended-firmware.pages.dev/design/rfid.html).

