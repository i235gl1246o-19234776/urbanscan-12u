# Firmware

Бортовая прошивка инженерной модели. C++17, без вендорских SDK.

## Сборка и запуск

```powershell
powershell -ExecutionPolicy Bypass -File ..\scripts\build.ps1
..\build\simulator.exe
```

Свой кадр вместо синтетического 64×64 и отдельная папка для результатов:

```powershell
..\build\simulator.exe --frame ..\assets\frame.pgm --out-dir ..\build\frame
```

`--frame` принимает бинарный PGM (P5, 8 бит), размер — до лимита чанк-протокола
(`uint16` чанков × 96 байт). `--out-dir` создаётся автоматически.

Или вручную:

```bash
g++ -std=c++17 -O2 -Wall -Wextra -I include \
  src/types.cpp src/crc16.cpp src/frame.cpp src/power.cpp src/adcs.cpp \
  src/payload.cpp src/flight_computer.cpp src/simulator.cpp \
  -o ../build/simulator.exe
```

## Что внутри

| Файл | Назначение |
|---|---|
| `types.hpp` | `Mode`, `Command`, `Telemetry`, `ImageChunk` |
| `hal.hpp` | интерфейсы `IClock`, `IPowerHal`, `IAdcsHal`, `IRadio`, `IPayload` |
| `power.cpp` | модель АКБ, SOC, напряжение, разрешение ПН |
| `adcs.cpp` | PD-закон, оценка settled |
| `payload.cpp` | синтетический снимок 64×64 или загруженный PGM, нарезка на чанки |
| `flight_computer.cpp` | автомат режимов, FDIR, телеметрия |
| `frame.cpp`, `crc16.cpp` | кадры и CRC-16/CCITT |
| `simulator.cpp` | модели среды, сценарий, запись `<out-dir>/*` |

## Выход симулятора

По умолчанию `build/`, с `--out-dir` — указанная папка:

- `<out-dir>/telemetry.csv` — телеметрия каждые 10 с;
- `<out-dir>/radio.bin` — все кадры в wire-формате;
- `<out-dir>/source_image.pgm` — эталон последнего снимка;
- `<out-dir>/summary.json` — сводка, включая размер кадра.

Проверка тракта с реальным кадром: `make frame` (или шаг в
`scripts/test.ps1`) запускает симулятор с `assets/frame.pgm` — реальным
радиолокационным снимком Самары (NASA/JPL-Caltech, PIA01823, public domain),
128×128, и декодирует принятые снимки: pixel-exact по всем 16 384 пикселям.
Визуальное сравнение «эталон / принято / разница» — `scripts/run_real_frame.ps1`.

## Тесты

```powershell
..\build\tests.exe
```

Покрыты CRC, кадры, питание, ПН, переходы автомата (перегрев и `ResetFault`),
а также загрузчик PGM: LF/CRLF-заголовки, битый magic, усечённые данные.
