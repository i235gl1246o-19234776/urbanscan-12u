# Firmware

Бортовая прошивка инженерной модели. C++17, без вендорских SDK.

## Сборка и запуск

```powershell
powershell -ExecutionPolicy Bypass -File ..\scripts\build.ps1
..\build\simulator.exe
```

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
| `payload.cpp` | синтетический снимок 64×64, нарезка на чанки |
| `flight_computer.cpp` | автомат режимов, FDIR, телеметрия |
| `frame.cpp`, `crc16.cpp` | кадры и CRC-16/CCITT |
| `simulator.cpp` | модели среды, сценарий, запись `build/*` |

## Выход симулятора

- `build/telemetry.csv` — телеметрия каждые 10 с;
- `build/radio.bin` — все кадры в wire-формате;
- `build/source_image.pgm` — эталон последнего снимка;
- `build/summary.json` — сводка.

## Тесты

```powershell
..\build\tests.exe
```

Покрыты CRC, кадры, питание, ПН и переходы автомата, включая перегрев и
`ResetFault`.
