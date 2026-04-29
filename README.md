# rrs-pybridge

Плагин для **Russian Railway Simulator (RRS)**, который выводит телеметрию (скорость, давления, положения рукояток, лампы и т.д.) в **UDP** и принимает управляющие команды по **TCP**. Сделан, чтобы из Python (или любого языка, умеющего в сокеты) можно было читать состояние локомотива и эмулировать нажатия — в первую очередь для адаптации внешних железяк типа БИЛ.

В архиве:

* `plugin/` — исходники C++ плагина (`pybridge.dll`/`pybridge.so`), CMakeLists, конфиг.
* `python/` — Python-пакет `pyrrs` (UDP-listener в фоне, TCP-команды, готовый маппинг сигналов под ВЛ60к/пк).
* `examples/print_telemetry.py` — минимальный пример: печатает скорость и давления в реальном времени.
* `integrate-into-RRS.patch` — патч, который кладёт всё в дерево RRS одной командой.
* `.github/workflows/build.yml` — CI: на каждом push автоматически собирает Linux `.so` и Windows `.dll` и кладёт в раздел Releases.
* `prebuilt/` — сюда CI кладёт собранные бинарники.

> **Прекомпилированные бинарники.** Я не могу запушить их напрямую в этот репо — плагин линкуется против `device.dll`/`Journal.dll` и т.д. конкретной сборки RRS, поэтому собирать их безопаснее у тебя, теми же тулчейном и Qt, что и сам симулятор. CI-workflow ниже соберёт их сам, как только ты сделаешь первый `git push`. Если очень хочется — собери локально по инструкции ниже.

---

## Что внутри

### Архитектура

RRS уже умеет грузить **одну** DLL как «control panel» (см. `cfg/control-panel.xml`). DLL должна экспортировать `getInterfaceDevice()` и реализовать класс `VirtualInterfaceDevice`. Симулятор присылает в неё `feedback_signals` (1000 аналоговых сигналов: скорость, давления, лампы, …) через слот `receiveFeedback`, и принимает обратно `control_signals` через сигнал `sendControlSignals`.

`pybridge` — это такой плагин. На каждый `process()` тик он:

1. Сериализует `feedback_signals.analogSignal[0..999]` в JSON.
2. Шлёт UDP-датаграмму на адрес из конфига (по умолчанию `127.0.0.1:54321`).
3. Дублирует тот же JSON всем подключенным TCP-клиентам.
4. Эмитит накопленные `control_signals` обратно в RRS.

Когда TCP-клиент пишет строку вида `{"control":{"<index>": <value>, ...}}`, плагин обновляет соответствующие `control_signals` (`CS_RBS=1`, `CS_BRAKE_CRANE=2`, …).

### Протокол

#### UDP, RRS → клиент (одна датаграмма за тик)

```json
{
  "t": 1745000123456,
  "count": 1000,
  "active": [38, 47, 48, 49, 50, ...],
  "values": [0.0, 0.0, ..., 23.5, ..., 0.32, ...]
}
```

* `t` — `QDateTime::currentMSecsSinceEpoch()` (мс).
* `count` — длина `values`.
* `active` — индексы сигналов, у которых `is_active=true` в RRS.
* `values` — массив (или объект, см. `FullArray=0` в конфиге) значений по индексам.

#### TCP, клиент → RRS (newline-delimited JSON)

```json
{"control": {"1": 1.0, "2": 3.0, "3": 0.5}}
```

Плагин отвечает строкой `{"ack": <количество_обновлённых>}` или `{"error": "..."}`.

Расшифровка индексов — в исходниках конкретного локомотива RRS (`addons/<series>/<vehicle>-equipment/include/<vehicle>-signals.h`). Для ВЛ60 готовый словарь уже зашит в `python/pyrrs/signals/vl60.py`.

### Какие данные доступны

`feedback_signals_t` — массив 1000 float-сигналов. Конкретный индекс зависит от локомотива; для ВЛ60к/пк это, например (см. `addons/vl60/vl60-equipment/include/vl60-signals.h`):

| Индекс | Сигнал |
|--:|---|
| 38 | `CAB1_3SL2M_SPEED` — стрелка скоростемера |
| 40 | `CAB1_P_AUX_PRESSURE` |
| 47 | `CAB1_PRESSURE_BC` — тормозные цилиндры |
| 48 | `CAB1_PRESSURE_FL` — главный резервуар |
| 49 | `CAB1_PRESSURE_BP` — тормозная магистраль |
| 50 | `CAB1_PRESSURE_ER` — уравнительный резервуар |
| 53 | `CAB1_KM_MAIN_HANDLE_POS` — главная рукоятка КМ |
| 57 | `CAB1_BRAKE_CRANE_HANDLE_POS` |
| 58 | `CAB1_LOCO_CRANE_HANDLE_POS` |

Полный список — в `python/pyrrs/signals/vl60.py`. Под другие серии (2ЭС5К, ЭП1, …) маппинг можно сделать копированием соответствующего хедера из аддона RRS.

---

## Установка плагина в RRS

### Способ 0 (самый быстрый): один Python-скрипт

```bash
# Windows
python tools\install.py "C:\Games\RRS"

# Linux
python tools/install.py ~/RRS
```

`install.py` сам:

1. кладёт нужный `pybridge.dll` (Windows) или `pybridge.so` (Linux) из `prebuilt/` в `<RRS>/plugins/`,
2. кладёт дефолтный `pybridge.xml` в `<RRS>/cfg/devices/pybridge/`,
3. правит `<RRS>/cfg/control-panel.xml`: `Allow=1`, `Plugin=pybridge`, `ConfigDir=devices/pybridge` (с бэкапом `control-panel.xml.bak`),
4. опционально стартует `RRS.exe` если передать `--launch`.

Откатить:

```bash
python tools/install.py /path/to/RRS --uninstall
```

«Установить + запустить + сразу печатать телеметрию»:

```bash
python tools/run_telemetry.py /path/to/RRS
```

### Способ 1: применить готовый патч (для разработки)

```bash
git clone https://github.com/maisvendoo/RRS.git
cd RRS
git checkout v1.9.0-devel
git am < /path/to/integrate-into-RRS.patch
# дальше — обычная сборка RRS
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
```

После сборки в папке `plugins/` появится `pybridge.dll` (Windows) или `pybridge.so` (Linux), а в `cfg/devices/pybridge/` — конфиг.

### Способ 2: вручную

1. Скопировать папку `plugin/` репозитория в `RRS/simulator/pybridge/` (структуру не менять: `include/`, `src/`, `CMakeLists.txt`).
2. Скопировать `plugin/cfg/pybridge.xml` в `RRS/cfg/devices/pybridge/pybridge.xml`.
3. В `RRS/simulator/CMakeLists.txt` добавить строку рядом с `add_subdirectory (modbus)`:
   ```cmake
   add_subdirectory (pybridge)
   ```
4. Пересобрать RRS как обычно.

### Активация

В `RRS/cfg/control-panel.xml`:

```xml
<ControlPanel>
    <Allow>1</Allow>
    <Plugin>pybridge</Plugin>
    <ConfigDir>devices/pybridge</ConfigDir>
    <RequestInterval>20</RequestInterval>   <!-- 50 Гц -->
    <Vehicle>0</Vehicle>
</ControlPanel>
```

Сетевые параметры — в `RRS/cfg/devices/pybridge/pybridge.xml`:

```xml
<Config>
    <Network>
        <UdpHost>127.0.0.1</UdpHost>
        <UdpPort>54321</UdpPort>
        <TcpHost>127.0.0.1</TcpHost>
        <TcpPort>54322</TcpPort>
    </Network>
    <Feedback>
        <FullArray>1</FullArray>
        <OnlyActive>0</OnlyActive>
    </Feedback>
</Config>
```

---

## Использование из Python

### Установка

```bash
cd python
pip install -e .
```

или прямо из git, без клонирования:
```bash
pip install "git+https://github.com/raildriver3/rrs-pybridge.git#subdirectory=python"
```

### Минимальный пример

```python
from pyrrs import RRSClient
from pyrrs.signals import vl60 as sig

with RRSClient() as rrs:
    while True:
        speed   = rrs.get(sig.CAB1_3SL2M_SPEED)
        bp_kpa  = rrs.get(sig.CAB1_PRESSURE_BP)
        er_kpa  = rrs.get(sig.CAB1_PRESSURE_ER)
        bc_kpa  = rrs.get(sig.CAB1_PRESSURE_BC)
        kme     = rrs.get(sig.CAB1_KM_MAIN_HANDLE_POS)
        print(f"V={speed:5.1f}  ТМ={bp_kpa:.2f}  УР={er_kpa:.2f}  ТЦ={bc_kpa:.2f}  KM={kme:+.1f}")
```

Готовая версия — `examples/print_telemetry.py`.

### Отправка управляющих команд

```python
rrs.send_control({
    1: 1.0,        # CS_RBS — нажатие РБС
    2: 3,          # CS_BRAKE_CRANE — поездное положение крана машиниста
    3: 0.5,        # CS_LOCO_CRANE
})
```

Соответствие имён `CS_*` и индексов — в `simulator/device/include/control-signals.h` оригинального RRS.

### API библиотеки `pyrrs`

```python
RRSClient(udp_listen=("0.0.0.0", 54321), tcp_target=("127.0.0.1", 54322), on_frame=None)
    .get(index: int) -> float        # текущее значение сигнала
    .is_active(index) -> bool        # флаг активности от RRS
    .frame                           # FeedbackFrame (snapshot)
    .send_control({idx: value})      # пушит control_signals
    .close()
```

---

## Локальная сборка плагина (без CI)

Стандартная сборка через RRS делает всё сама. Если хочется собрать только плагин:

### Linux

```bash
sudo apt install qt6-base-dev qt6-tools-dev cmake g++
git clone https://github.com/maisvendoo/RRS.git RRS
cd RRS && git checkout v1.9.0-devel
git am < /path/to/integrate-into-RRS.patch
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --target pybridge -j
ls plugins/pybridge.so
```

### Windows (MSVC + Qt6 + CMake)

```powershell
git clone https://github.com/maisvendoo/RRS.git RRS
cd RRS
git checkout v1.9.0-devel
git am - < integrate-into-RRS.patch
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_PREFIX_PATH=C:\Qt\6.6.0\msvc2019_64
cmake --build build --target pybridge --config Release
copy build\plugins\pybridge.dll <папка_релиза_RRS>\plugins\
```

---

## CI: автосборка прекомпилированных бинарников

В `.github/workflows/build.yml` лежит готовый workflow. Он:

1. Стягивает upstream `maisvendoo/RRS@v1.9.0-devel`.
2. Прикладывает `integrate-into-RRS.patch`.
3. Ставит Qt6 через `aqtinstall` и зависимости.
4. Собирает таргет `pybridge` под Linux x86_64 и Windows x86_64.
5. Публикует `pybridge.so` и `pybridge.dll` как артефакты пайплайна и (при тегах вида `v1.0.0`) — в раздел Releases.

После первого `git push` зайди во вкладку **Actions** репозитория, дождись зелёного билда и скачай артефакты.

---

## Лицензия

GPL-3.0-or-later (та же, что у RRS).
