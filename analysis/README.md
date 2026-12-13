# Analysis

Расчёты проекта без тяжёлых зависимостей: `math`, `dataclasses`, `json`, `pathlib`.

## Запуск

```powershell
$env:PYTHONPATH="analysis"
python -m urbanscan_analysis.cli report
python -m urbanscan_analysis.cli check
```

`report` пишет `docs/calculations.md` и `build/analysis.json`.
`check` печатает PASS/FAIL и возвращает код 1 при провале.

## Модули

| Модуль | Что считает |
|---|---|
| `optics.py` | GSD, полоса, детектор, дифракционный предел, требуемый фокус |
| `orbit.py` | период, скорость, наклонение ССО, ground track, revisit |
| `link.py` | FSPL, усиление антенны, C/N0, Eb/N0, запас, объём сеанса |
| `power.py` | приход/расход за виток, разряд АКБ |
| `mass.py` | весовая ведомость и резерв |
| `budget.py` | смета и резерв |
| `report.py` | Markdown/JSON и сводка проверок |

## Допущения

- круговая орбита 500 км, J2-прецессия, без атмосферы;
- наведение ±30° для доступа к цели;
- 6S Li-ion АКБ, 60 Вт·ч, 50 Вт СБ;
- X-band 8,2 ГГц, 10 Вт, антенна 3 м, скорость 60 Мбит/с;
- масса и бюджет — проектные оценки.

## Тесты

```powershell
$env:PYTHONPATH="analysis"
python -m unittest discover -s analysis/tests -v
```
