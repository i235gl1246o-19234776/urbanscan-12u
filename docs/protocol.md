# Протокол обмена «УрбанСкан-12U»

## 1. Кадр

Все числа — little-endian.

| Смещение | Размер | Поле | Значение |
|---:|---:|---|---|
| 0 | 2 | sync | `AA 55` |
| 2 | 1 | version | 1 |
| 3 | 1 | type | 1 = telemetry, 2 = image, 3 = log |
| 4 | 2 | sequence | номер кадра, 0…65535 |
| 6 | 4 | timestamp_ms | время от включения, мс |
| 10 | 2 | payload_len | длина полезной нагрузки |
| 12 | N | payload | данные |
| 12+N | 2 | crc16 | CRC-16/CCITT-FALSE по version…payload |

CRC: полином `0x1021`, начальное значение `0xFFFF`, без отражения,
`xorout = 0`. Проверочное значение для строки `123456789` — `0x29B1`.

## 2. Телеметрия (type = 1)

Полезная нагрузка — 108 байт, формат Python: `<IIBddddd3d3dBIIH`.

| Поле | Тип | Ед. | Комментарий |
|---|---|---|---|
| sequence | u32 | — | сквозной номер телеметрии |
| timestamp_ms | u32 | мс | время с включения |
| mode | u8 | — | 0 BOOT, 1 SAFE, 2 NOMINAL, 3 PAYLOAD, 4 DOWNLINK, 5 FAULT |
| battery_v | f64 | В | напряжение АКБ |
| soc_pct | f64 | % | заряд |
| solar_w | f64 | Вт | мощность СБ |
| load_w | f64 | Вт | текущая нагрузка |
| temperature_c | f64 | °C | температура |
| attitude_deg | 3 × f64 | ° | крен, тангаж, рыскание |
| rates_dps | 3 × f64 | °/с | угловые скорости |
| payload_on | u8 | — | 0/1 |
| payload_frames | u32 | — | отправлено кадров ПН |
| downlink_packets | u32 | — | отправлено пакетов вниз |
| error_flags | u16 | — | битовая маска |

Биты ошибок:

| Бит | Флаг |
|---:|---|
| 0 | LOW_BATTERY |
| 1 | OVERTEMP |
| 2 | PAYLOAD |
| 3 | RADIO |
| 4 | ADCS |
| 5 | WATCHDOG |

## 3. Изображение (type = 2)

Заголовок — 13 байт, формат Python: `<HHHHHBH`.

| Поле | Тип | Комментарий |
|---|---|---|
| frame_id | u16 | номер снимка |
| chunk_index | u16 | номер чанка, с 0 |
| chunk_count | u16 | всего чанков |
| width | u16 | ширина, px |
| height | u16 | высота, px |
| format | u8 | 0 = 8-bit PGM |
| data_len | u16 | длина данных в этом пакете |
| data | bytes | пиксели |

Сборка: чанки складываются по `chunk_index`, проверяется, что собрано
`width × height` байт. Для 64×64 и чанка 96 байт получается 43 пакета,
для 128×128 — 171 пакет.

## 4. Пример

```text
AA 55 01 01 2A 00 10 27 00 00 6C 00 ...
│     │  │  │     │        │
│     │  │  │     │        └ payload_len = 108
│     │  │  │     └ timestamp_ms = 10000
│     │  │  └ sequence = 42
│     │  └ type = TELEMETRY
│     └ version = 1
└ sync
```

## 5. Совместимость

- C++: `firmware/include/frame.hpp`, `firmware/src/frame.cpp`, `types.cpp`.
- Python: `groundstation/urbanscan_gs/protocol.py`, `telemetry.py`, `image.py`.
- Изменение формата требует одновременного обновления обеих реализаций и тестов
  `firmware/tests/test_main.cpp`, `groundstation/tests/test_gs.py`.
