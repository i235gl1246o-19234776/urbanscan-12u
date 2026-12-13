# Ground station

Декодер телеметрии и сборщик изображений для `build/radio.bin`.

## Запуск

Из корня репозитория:

```powershell
$env:PYTHONPATH="groundstation"
python -m urbanscan_gs.cli decode --input build/radio.bin --out-dir build/gs --compare build/source_image.pgm
```

Вывод:

```text
frames: 1329  {'TELEMETRY': 1200, 'IMAGE': 129}
telemetry: 1200 packets, 1..5996 s, modes ['BOOT', 'DOWNLINK', 'FAULT', 'NOMINAL', 'PAYLOAD', 'SAFE']
power: SOC 83.0..100.0 %, T 15.0..85.0 C
error flags seen: ['ADCS', 'OVERTEMP']
images: 3 -> build\gs
image check: MATCH (0/4096 pixels differ)
```

## Что делает

| Модуль | Назначение |
|---|---|
| `protocol.py` | Поиск sync, проверка CRC, разбор кадров |
| `telemetry.py` | 108-байтовая телеметрия → dataclass/CSV |
| `image.py` | Сборка чанков в PGM, сравнение изображений |
| `cli.py` | Команды `decode` и `summary` |

## Выходные файлы

- `build/gs/telemetry.csv` — декодированная телеметрия;
- `build/gs/image_0001.pgm` … `image_0003.pgm` — собранные снимки;
- код возврата `3`, если сравнение с эталоном не совпало.

## Тесты

```powershell
$env:PYTHONPATH="groundstation"
python -m unittest discover -s groundstation/tests -v
```
