# ML: поиск изменений застройки

Модуль сравнивает два разновременных снимка одного участка и строит маску
появившихся или исчезнувших построек. Модель — **Siamese U-Net**: общий
энкодер обрабатывает «до» и «после», разность признаков `|f_A − f_B|`
подаётся в декодер со skip-связями, на выходе — вероятность изменения для
каждого пикселя.

Реализация без внешних зависимостей: только стандартная библиотека Python
(свёртки, backprop, Adam, метрики и запись PNG/PGM написаны вручную). Это
позволяет гонять обучение и тесты в том же окружении, что и остальной проект.

## Быстрый старт

```powershell
$env:PYTHONPATH="ml"

# полный цикл: сгенерировать данные, обучить модель, найти изменения
python -m urbanscan_ml.cli demo --out-dir build/ml/demo --preview docs/change_detection.png

# только синтетический датасет (PGM + manifest.json + preview.png)
python -m urbanscan_ml.cli synth --out build/ml/synth --samples 8 --size 64

# обучение с сохранением весов в JSON
python -m urbanscan_ml.cli train --out build/ml/model.json --steps 80

# поиск изменений по двум PGM (маска + метрики, если есть эталон)
python -m urbanscan_ml.cli detect ^
    --pre build/ml/demo/scene_pre.pgm ^
    --post build/ml/demo/scene_post.pgm ^
    --model build/ml/demo/model.json ^
    --label build/ml/demo/scene_label.pgm ^
    --out-dir build/ml/detect
```

`make ml` выполняет тот же demo-прогон и завершается с ошибкой, если IoU на
контрольной сцене ниже 0,6.

## Результат demo-прогона

| Параметр | Значение |
|---|---:|
| Параметров в модели | 3 833 |
| Обучающих / валидационных пар | 24 / 8 |
| Шагов обучения (Adam, batch 2) | 80 |
| Loss (BCE + Dice) | 1,864 → 0,068 |
| IoU на валидации, 32×32 | 1,000 |
| IoU на новой сцене 64×64 | 1,000 (36 px изменения, 0 ложных) |

Валидация — синтетические сцены, которых не было в обучении. Метрики на
реальных снимках будут ниже: см. ограничения в [`docs/ml.md`](../docs/ml.md).

## Файлы

| Файл | Что делает |
|---|---|
| `urbanscan_ml/nn.py` | свёртки, ReLU, upsampling, concat, BCE/Dice, Adam |
| `urbanscan_ml/siamese_unet.py` | Siamese U-Net: forward/backward, save/load JSON |
| `urbanscan_ml/dataset.py` | генератор синтетических пар, PGM I/O |
| `urbanscan_ml/train.py` | цикл обучения, автоподбор `pos_weight` |
| `urbanscan_ml/metrics.py` | IoU, precision, recall, F1, pixel accuracy |
| `urbanscan_ml/imaging.py` | запись PNG и превью «до / после / маска» |
| `urbanscan_ml/cli.py` | команды `synth`, `train`, `detect`, `demo` |
| `tests/test_ml.py` | unit-тесты, включая численную проверку градиентов |

## Тесты

```powershell
$env:PYTHONPATH="ml"
python -m unittest discover -s ml/tests -v
```

Тесты проверяют форму тензоров, численно сверяют backprop с конечными
разностями, сохранение/загрузку весов, метрики, I/O и CLI. Обучение в тестах
идёт на маленькой конфигурации (~2 с); полный прогон — `make ml`.
