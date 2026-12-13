# Реальный кадр для полезной нагрузки

`frame.pgm` — реальный радиолокационный снимок Самары, приведённый к формату
бортовой ПН: 128 × 128, 8-битный PGM (P5).

## Источник

- **NASA/JPL-Caltech**, *Space Radar Image of Samara, Russia*, PIA01823.
- Public domain.
- Оригинал: <https://images-assets.nasa.gov/image/PIA01823/PIA01823~medium.jpg>
- Локальная копия оригинала: `samara_radar_source.jpg` (1280 × 672).

## Как получен `frame.pgm`

1. Из оригинала вырезан квадрат `(600, 0) … (1272, 672)` — город, Волга и пойма.
2. Переведён в grayscale.
3. Контраст повышен в 1.25 раза.
4. Уменьшен до 128 × 128 (Lanczos).
5. Записан как бинарный PGM P5.

`frame_preview.png` — удобный PNG-превью.

## Запуск

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_real_frame.ps1
```

Симулятор загрузит `assets/frame.pgm`, нарежет его на 171 чанк по 96 байт,
отправит три снимка и положит результаты в `build\real`.
