# OrcaSlicer

[Snapmaker U1](../README.md) / OrcaSlicer

## Оглавление

- [Обновление профилей](#update)
- [Настройки печати](#print)
- [Синхронизация катушек](#spools)
- [Отличия от базовых профилей](#diff)

<a id="update"></a>
## Обновление профилей

Слева — настройки системного профиля из установленной OrcaSlicer, справа — мои сохранённые значения. В G-code строки с `−` удалены, с `+` добавлены. Несохранённые изменения проекта в сравнение не попадают.

Чтобы обновить [копии профилей](../orca-configs/) и эту страницу, сохраняю профили в OrcaSlicer и запускаю [скрипт](../scripts/sync_orca.py) из корня репозитория:

```powershell
python scripts/sync_orca.py
```

Скрипт не меняет настройки в OrcaSlicer. В копиях нет адресов принтера и полей авторизации. Содержимое `orca-configs/` и сравнение ниже обновляются при каждом запуске.

<details>
<summary><strong>Как читать варианты голов, позиции в JSON и nil</strong></summary>

Под параметром указано, для каких голов или вариантов изменилось значение. Если порядок неизвестен, показаны позиции в массиве JSON, начиная с 1.

В профиле процесса `nil` означает «взять значение из базового профиля». Скрипт сравнивает значения после наследования.

У `filament_retraction_length` в профиле пластика `nil` означает, что пластик не переопределяет длину отката из профиля принтера. Это не нулевой откат.

| Вариант и режим | T0 | T1 | T2 | T3 |
|---|---:|---:|---:|---:|
| Standard, обычный | 1 | 5 | 9 | 13 |
| Standard, тихий | 2 | 6 | 10 | 14 |
| High Flow, обычный | 3 | 7 | 11 | 15 |
| High Flow, тихий | 4 | 8 | 12 | 16 |

Так устроены **лимиты ускорения из 16 значений**. Например, `[1, 5, 9, 13]` означает, что лимит изменён для всех четырёх голов в обычном режиме Standard. Наличие позиций тихого режима в профиле не означает, что принтер его использует.

В **массивах из 8 значений** разделения по режимам нет: Standard — `[1, 3, 5, 7]`, High Flow — `[2, 4, 6, 8]`.

У **пластика** свой порядок: Direct Drive Standard, High Flow, Extra High Flow, затем три варианта Bowden в том же порядке.

</details>

<a id="print"></a>
## Настройки печати

- **Шум при печати поддержек:** в отдельном тесте при снижении обычного ускорения с 10 000 до 3 000 мм/с² стало заметно тише. Это результат теста, а не текущая настройка обоих профилей.

- **Подъём Z:** в тесте при высоте 0,4 мм стол двигался тише на «Обычном», чем на «Авто».
- **Поправка для пластины:** в моём стартовом G-code значение `Z_OFFSET` −0,07 мм указано для `G28 Z` и `BED_MESH_CALIBRATE` только в ветке `High Temp Plate`. Для «Текстурного листа с PEI» эта ветка не выполняется.
- **Сетка перед печатью:** стартовый G-code передаёт `PROBE_COUNT` из `bed_mesh_probe_count` в `BED_MESH_CALIBRATE`. Для конкретной модели число точек можно посмотреть в нарезанном G-code.
- **Башня:** в тесте `! default` при смене голов хватило 15 мм³. Текущее значение см. в строке `prime_volume`.
- **Вентилятор крышки:** изменение `FAN_SPEED` для `strong cooling` и `weak cooling` видно в `machine_start_gcode`. Влияние на шум и температуру пока не проверил.

<a id="spools"></a>
## Синхронизация катушек

[OrcaSlicer 2.5.0](https://github.com/OrcaSlicer/OrcaSlicer/tree/40ecc66f78ed72dc368e0c1ebe40d77f00cc8a19) берёт производителя (`VENDOR`), тип, разновидность и цвет из `print_task_config`, температуры — из `filament_detect`. Поле `MANUFACTURER` в подборе профиля не участвует.

В версии 2.5.0 для точного совпадения нужен производитель `Bambu Lab`. В Nightly с [исправлением №16300](https://github.com/OrcaSlicer/OrcaSlicer/pull/16300) подходят и `Bambu`, и `Bambu Lab`. На четырёх катушках правильно подобрались профили Lite, Matte, Basic и Basic.

<a id="diff"></a>
## Отличия от базовых профилей

<!-- AUTO -->

OrcaSlicer `2.6.0-dev` · профилей: 6

<details>
<summary><strong>Принтер: ! Snapmaker U1</strong></summary>

База: `Snapmaker U1 (0.4 nozzle)` · [Мой JSON](../orca-configs/machine/%21%20Snapmaker%20U1.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `machine_max_acceleration_extruding`<br>Standard, обычный: T0–T3 | Верхний предел ускорения при движении с подачей пластика, мм/с². | `20000` | `7000` |
| `machine_max_acceleration_x`<br>Standard, обычный: T0–T3 | Предельное ускорение по оси X в профиле принтера, мм/с². | `20000` | `7000` |
| `machine_max_acceleration_y`<br>Standard, обычный: T0–T3 | Предельное ускорение по оси Y в профиле принтера, мм/с². | `20000` | `7000` |
| `max_resonance_avoidance_speed` | Верхняя граница диапазона скоростей, которого слайсер избегает при включённом обходе резонансов, мм/с. | `90` | `85` |
| `min_resonance_avoidance_speed` | Нижняя граница диапазона скоростей, которого слайсер избегает при включённом обходе резонансов, мм/с. | `40` | `55` |
| `retraction_length`<br>Standard: T0–T3 | На сколько миллиметров экструдер втягивает нить перед перемещением, чтобы пластик не подтекал. | `1.5` | `1` |
| `z_hop_types`<br>Standard: T0–T3 | Способ подъёма сопла над деталью при перемещениях. Normal Lift — обычный подъём, Auto Lift — автоматический выбор. | `Auto Lift` | `Normal Lift` |

**`machine_start_gcode`**

Команды, которые слайсер добавляет в начало задания для подготовки принтера к печати.

```diff
@@ -13,5 +13,5 @@
 {if min_vitrification_temperature <= 50}
-SET_PURIFIER_MODE MODE=1 DESIRE_TEMP=42 ALARM_TEMP=48 FAN_SPEED=0.6 DELAY_OFF=0 ; strong cooling
+SET_PURIFIER_MODE MODE=1 DESIRE_TEMP=42 ALARM_TEMP=48 FAN_SPEED=0.3 DELAY_OFF=0 ; strong cooling ; Поменял FAN_SPEED=0.6 на 0.3
 {elsif min_vitrification_temperature <= 70}
-SET_PURIFIER_MODE MODE=1 DESIRE_TEMP=45 ALARM_TEMP=51 FAN_SPEED=0.6 DELAY_OFF=0 ; weak cooling
+SET_PURIFIER_MODE MODE=1 DESIRE_TEMP=45 ALARM_TEMP=51 FAN_SPEED=0.3 DELAY_OFF=0 ; weak cooling ; Поменял FAN_SPEED=0.6 на 0.3
 {else}
@@ -21,3 +21,3 @@
 DEFECT_DETECT_NOODLE_FIRST
-;===== 床面异物检测 ========
+;===== Check the bed for foreign objects ========
 T{initial_extruder}
@@ -25,6 +25,6 @@
 DEFECT_DETECTION_DETECT_BED
-;===== 取放头检测 =================
+;===== Check toolhead pickup and docking =================
 SM_PRINT_CHECK_SWITCH_EXTRUDER
 
-;===== 自动进料 & 挤出流量 & 预挤出 ======================
+;===== Automatic filament loading, flow calibration, and pre-extrusion ======================
 SM_PRINT_EXTRUDER_PREHEAT EXTRUDER=1 TEMP=140
@@ -45,3 +45,3 @@
 
-;==== 预挤出耗材 =====
+;==== Filament pre-extrusion =====
 M104 T{initial_extruder} S{nozzle_temperature[initial_extruder]}
@@ -52,3 +52,3 @@
 
-;===== 粗回零 =================
+;===== Coarse homing =================
 T{initial_extruder}
@@ -63,3 +63,3 @@
 
-;===== 检测钢板 =================
+;===== Detect the steel build plate =================
 M107
@@ -67,3 +67,3 @@
 
-;===== 深度清洁喷嘴 =================
+;===== Thorough nozzle cleaning =================
 M106 S255
@@ -83,3 +83,3 @@
 
-;===== 精回零 =================
+;===== Precise homing =================
 M106 S255
@@ -99,3 +99,3 @@
 
-;===== 热床调平 =================
+;===== Bed leveling =================
 M107
@@ -112,3 +112,3 @@
 
-;===== 画起始线 =================
+;===== Print the prime line =================
 G90
```

</details>

<details>
<summary><strong>Процесс: ! default hq</strong></summary>

База: `0.20 Standard @Snapmaker U1 (0.4 nozzle)` · [Мой JSON](../orca-configs/process/%21%20default%20hq.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `default_acceleration`<br>Standard: T0–T3 | Основное ускорение печати, если для участка не задано отдельное, мм/с². | `10000` | `7000` |
| `gap_infill_speed`<br>Standard: T0–T3 | Скорость заполнения узких зазоров между линиями, мм/с. | `250` | `30` |
| `initial_layer_infill_speed`<br>Standard: T0–T3 | Скорость печати заполнения первого слоя, мм/с. | `105` | `50` |
| `initial_layer_speed`<br>Standard: T0–T3 | Скорость печати первого слоя, кроме заполнения, мм/с. | `50` | `30` |
| `inner_wall_acceleration`<br>Standard: T0–T3 | Ускорение при печати внутренних стенок, мм/с². | `10000` | `7000` |
| `inner_wall_speed`<br>Standard: T0–T3 | Скорость печати внутренних стенок, мм/с. | `300` | `50` |
| `internal_solid_infill_speed`<br>Standard: T0–T3 | Скорость печати сплошного заполнения внутри модели, мм/с. | `250` | `100` |
| `outer_wall_speed`<br>Standard: T0–T3 | Скорость печати внешней стенки, мм/с. | `200` | `50` |
| `prime_volume` | Объём пластика, который выдавливается на башне для восстановления подачи после смены инструмента, мм³. | `45` | `15` |
| `sparse_infill_speed`<br>Standard: T0–T3 | Скорость печати разреженного заполнения, мм/с. | `270` | `100` |
| `support_interface_speed`<br>Standard: T0–T3 | Скорость печати контактных слоёв поддержки, прилегающих к модели, мм/с. | `80` | `100` |
| `top_surface_speed`<br>Standard: T0–T3 | Скорость печати видимой верхней поверхности, мм/с. | `200` | `30` |
| `travel_speed`<br>Standard: T0–T3 | Скорость перемещений без подачи пластика, мм/с. | `500` | `300` |
| `wall_loops` | Количество контуров, из которых слайсер формирует стенку модели. | `2` | `3` |

</details>

<details>
<summary><strong>Процесс: ! default</strong></summary>

База: `0.20 Standard @Snapmaker U1 (0.4 nozzle)` · [Мой JSON](../orca-configs/process/%21%20default.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `bridge_acceleration`<br>Standard: T0–T3 | Ускорение при печати мостов над пустотами, мм/с² или доля от основного ускорения. | `50%` | `1500` |
| `default_acceleration`<br>Standard: T0–T3 | Основное ускорение печати, если для участка не задано отдельное, мм/с². | `10000` | `2500` |
| `initial_layer_infill_speed`<br>Standard: T0–T3 | Скорость печати заполнения первого слоя, мм/с. | `105` | `100` |
| `initial_layer_travel_acceleration`<br>Standard: T0–T3 | Ускорение перемещений без подачи пластика на первом слое, мм/с² или доля от ускорения перемещений. | `100%` | `1000` |
| `inner_wall_acceleration`<br>Standard: T0–T3 | Ускорение при печати внутренних стенок, мм/с². | `10000` | `3000` |
| `internal_solid_infill_acceleration`<br>Standard: T0–T3 | Ускорение при печати сплошного заполнения внутри модели, мм/с² или доля от основного ускорения. | `100%` | `5000` |
| `outer_wall_acceleration`<br>Standard: T0–T3 | Ускорение при печати внешней стенки, мм/с². | `5000` | `3000` |
| `prime_volume` | Объём пластика, который выдавливается на башне для восстановления подачи после смены инструмента, мм³. | `45` | `15` |
| `skeleton_infill_density` | Плотность заполнения сердцевины модели при раздельной настройке сердцевины и оболочки, %. | `25%` | `10%` |
| `skin_infill_density` | Плотность заполнения у поверхности модели при раздельной настройке сердцевины и оболочки, %. | `25%` | `10%` |
| `sparse_infill_acceleration`<br>Standard: T0–T3 | Ускорение при печати разреженного заполнения, мм/с² или доля от основного ускорения. | `100%` | `5000` |
| `support_interface_speed`<br>Standard: T0–T3 | Скорость печати контактных слоёв поддержки, прилегающих к модели, мм/с. | `80` | `85` |
| `travel_acceleration`<br>Standard: T0–T3 | Ускорение перемещений без подачи пластика, мм/с². | `10000` | `5000` |
| `wall_loops` | Количество контуров, из которых слайсер формирует стенку модели. | `2` | `3` |

</details>

<details>
<summary><strong>Пластик: ! Bambu PLA Basic</strong></summary>

База: `Bambu PLA Basic @System` · [Мой JSON](../orca-configs/filament/%21%20Bambu%20PLA%20Basic.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `complete_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки после завершения печати, %. | `70` | `0` |
| `during_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки во время печати, %. | `70` | `30` |
| `filament_cost` | Цена килограмма пластика для расчёта стоимости модели. На печать не влияет. | `15.99` | `1400` |
| `filament_max_volumetric_speed`<br>Direct Drive Standard | Максимальный объём пластика, который можно выдавить за секунду, мм³/с. Ограничивает скорость печати. | `12` | `20` |
| `filament_retraction_length`<br>Direct Drive Standard, Direct Drive High Flow, Direct Drive Extra High Flow | Длина отката нити для этого пластика, мм. Если задана, заменяет значение из профиля принтера. | `nil` | `0.4` |

`compatible_printers` — Список принтеров, для которых предназначен профиль. В экспорте базы нет, не сравнивался.

</details>

<details>
<summary><strong>Пластик: ! Bambu PLA Lite</strong></summary>

База: `Bambu PLA Lite @System` · [Мой JSON](../orca-configs/filament/%21%20Bambu%20PLA%20Lite.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `complete_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки после завершения печати, %. | `70` | `0` |
| `during_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки во время печати, %. | `70` | `30` |
| `filament_cost` | Цена килограмма пластика для расчёта стоимости модели. На печать не влияет. | `18.99` | `1400` |
| `filament_max_volumetric_speed`<br>Direct Drive Standard | Максимальный объём пластика, который можно выдавить за секунду, мм³/с. Ограничивает скорость печати. | `12` | `20` |
| `filament_retraction_length`<br>Direct Drive Standard, Direct Drive High Flow, Direct Drive Extra High Flow | Длина отката нити для этого пластика, мм. Если задана, заменяет значение из профиля принтера. | `nil` | `0.4` |

`compatible_printers` — Список принтеров, для которых предназначен профиль. В экспорте базы нет, не сравнивался.

</details>

<details>
<summary><strong>Пластик: ! Bambu PLA Matte</strong></summary>

База: `Bambu PLA Matte @System` · [Мой JSON](../orca-configs/filament/%21%20Bambu%20PLA%20Matte.json)

| Параметр | За что отвечает | База | Мой профиль |
|---|---|---|---|
| `complete_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки после завершения печати, %. | `70` | `0` |
| `during_print_exhaust_fan_speed`<br>Direct Drive Standard | Мощность вытяжки во время печати, %. | `70` | `30` |
| `filament_cost` | Цена килограмма пластика для расчёта стоимости модели. На печать не влияет. | `15.99` | `1400` |
| `filament_max_volumetric_speed`<br>Direct Drive Standard | Максимальный объём пластика, который можно выдавить за секунду, мм³/с. Ограничивает скорость печати. | `11` | `20` |
| `filament_retraction_length`<br>Direct Drive Standard, Direct Drive High Flow, Direct Drive Extra High Flow | Длина отката нити для этого пластика, мм. Если задана, заменяет значение из профиля принтера. | `nil` | `0.4` |

`compatible_printers` — Список принтеров, для которых предназначен профиль. В экспорте базы нет, не сравнивался.

</details>
