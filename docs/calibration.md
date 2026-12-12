# Калибровка принтера

[Snapmaker U1](../README.md) / Калибровка принтера

<details>
<summary><strong>Первый слой на PEI: настройка Z-offset</strong></summary>

На текстурированной PEI-пластине первый слой проверен со смещением датчика T0 **−0,02 мм**.

```ini
# extended/klipper/91_custom_z_offset.cfg
[inductance_coil extruder]
z_offset: -0.02
```

Значение из [91_custom_z_offset.cfg](../config/current/extended/klipper/91_custom_z_offset.cfg) заменяет штатное `z_offset: -0.05` в `printer.cfg`, а не прибавляется к нему.

**Как изменить зазор:**

- Чтобы приблизить сопло, увеличьте `z_offset`. С `-0.05` до `-0.02` — на 0,03 мм ближе.
- Чтобы отдалить сопло, уменьшите `z_offset`. С `+0.02` до `-0.02` — на 0,04 мм дальше.

В Fluidd поле Z Offset показывает текущее смещение активной головы, а не настройку датчика. У `SET_GCODE_OFFSET Z_ADJUST=+0.05` знак обратный: сопло отдаляется на 0,05 мм. При смене головы прошивка восстанавливает её индивидуальные смещения.

**Проверка:** после сохранения CFG выполните `RESTART` вне печати, затем заново выполните homing и постройте сетку стола. Проверьте первый слой на той же пластине. Для отката верните прежнее значение датчика и повторите проверку.

Для гладкой и текстурированной PEI-пластины такой способ описан в [инструкции Snapmaker](https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/first_layer_printing_troubleshooting_guide#adjust-z-offset-in-klipper-configuration-file). Производитель рекомендует менять значение шагами не более 0.05 мм и проверять первый слой. По инструкции остальные головы используют значение датчика `extruder`; их индивидуальные XYZ-калибровки отдельно не меняем.

</details>

<details>
<summary><strong>Как откалибровать стол и выбрать размер сетки</strong></summary>

**Штатная сетка 13×13** — 169 точек. В исходном `printer.cfg` уже задано `probe_count: 13, 13`. Если нет переопределений, ничего редактировать не нужно.

1. Дождитесь окончания печати. Установите чистую пластину и уберите со стола посторонние предметы.
2. На экране принтера откройте **Settings → Device Calibration**.
3. Выберите **Heated Bed Leveling** (выравнивание стола) и нажмите **Start** в правом верхнем углу.
4. Проверьте расчётное время, снова нажмите **Start**. После завершения нажмите **OK**.
5. В Fluidd откройте **Конфигурация → `snapmaker/bed_mesh_default.json`**. Проверьте, что файл обновился. В `profile.mesh_params` значения `x_count` и `y_count` должны быть равны `13`.

**Сетка 28×28 в Extended — эксперимент.** Число точек по X и Y задаёт `probe_count`, а не `samples`. Для 784 точек на участке 3–267 мм шаг составит около 9,78 мм. Такая сетка проходит [проверки прямоугольного стола с `bicubic`](https://github.com/Snapmaker/u1-klipper/blob/7ac453b50fe6779b2ec0b759038a17da5e6d671d/klippy/extras/bed_mesh.py#L457-L522) и [минимального шага 1 мм](https://github.com/Snapmaker/u1-klipper/blob/7ac453b50fe6779b2ec0b759038a17da5e6d671d/klippy/extras/bed_mesh.py#L1288-L1294). На моём U1 не проверял, сохранит ли процедура с экрана все 28×28 точек.

Пример переопределения в отдельном файле `extended/klipper/93_custom_mesh.cfg`:

```ini
[bed_mesh]
probe_count: 28, 28
```

Сохраните прежнюю сетку. После записи CFG вне печати выполните `RESTART` в консоли Fluidd. Дождитесь `ready`, проверьте загруженный `probe_count` и повторите выравнивание с экрана. Размер результата проверьте по новой сетке, а не по тексту CFG.

Для возврата к 13×13 уберите переопределение или задайте `probe_count: 13, 13`, повторите `RESTART` и заново откалибруйте стол.

Это настройка для калибровки с экрана. При запуске печати OrcaSlicer может передать своё число точек в `BED_MESH_CALIBRATE` через `PROBE_COUNT`.

[Инструкция Snapmaker: автоматическое выравнивание](https://wiki.snapmaker.com/en/snapmaker_u1/u1_poor_first_layer_adhesion)

</details>

<details>
<summary><strong>Как откалибровать смещения четырёх сопел по XYZ</strong></summary>

1. Вне печати откройте на экране принтера **Settings → Device Calibration**.
2. Выберите **Multi-toolhead Offset Calibration** (калибровка взаимных смещений голов).
3. Нажмите **Start** и выполните подсказки на экране до завершения процедуры.

[Инструкция Snapmaker: калибровка XYZ](https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/Core_Components_Maintenance_Guide)

</details>

<details>
<summary><strong>Как запустить Input Shaping и получить графики резонансов</strong></summary>

На экране U1 эта процедура называется **Vibration Compensation**. Snapmaker рекомендует повторить её после регулировки ремней и после установки [верхнего колпака](https://wiki.snapmaker.com/en/snapmaker_u1/top_cover).

**Если нужны графики**, перед запуском проверьте `debug: 1` в секции `[resonance_tester]`. В Extended для этого использую [92_custom_shaper_graphs.cfg](../config/current/extended/klipper/92_custom_shaper_graphs.cfg). Если добавили файл, выполните `RESTART` вне печати и дождитесь `ready`.

1. Дождитесь окончания печати. Освободите рабочую область и оставьте принтер на том месте, где он обычно печатает.
2. На экране откройте **Settings → Device Calibration**.
3. Включите **Vibration Compensation** (компенсация вибраций) и нажмите **Start**.
4. Дождитесь завершения. По [FAQ Snapmaker](https://wiki.snapmaker.com/en/FAQ/u1) процедура занимает около 5 минут с homing или 4 минут без него.

**Где найти графики:** в Fluidd откройте **Файлы → `shaper_calibrate`**. Файлы `calibration_data_x_*.png` и `calibration_data_y_*.png` относятся к осям X и Y. Выберите пару с датой последнего запуска.

**Пример с моего U1, 11 ноября 2026 года.** По горизонтали — частота в Гц. Пики показывают, на каких частотах сильнее откликается каждая ось.

![Резонансы оси X](images/shaper_x.png)

![Резонансы оси Y](images/shaper_y.png)

[Инструкция Snapmaker: компенсация вибраций](https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/xy_axis_layer_shifting)

</details>
