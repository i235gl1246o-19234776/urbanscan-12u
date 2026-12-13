"""Markdown/JSON engineering report."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from . import budget, constants as c, link, mass, optics, orbit, power


TARGETS = [
    ("Самара", 53.20, 50.10),
    ("Москва", 55.75, 37.62),
    ("Сочи", 43.60, 39.70),
    ("Норильск", 69.30, 88.20),
]


def fmt(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}".replace(".", ",")


def build_reports() -> dict:
    optics_report = optics.optics_report()
    link_report = link.link_report()
    power_report = power.power_report()
    mass_report = mass.mass_report()
    budget_report = budget.budget_report()
    period = orbit.orbital_period_s(c.ALTITUDE_M)
    velocity = orbit.orbital_velocity_m_s(c.ALTITUDE_M)
    inclination = orbit.sso_inclination_deg(c.ALTITUDE_M)
    revisits = [
        orbit.revisit_stats(name, lat, lon)
        for name, lat, lon in TARGETS
    ]
    return {
        "orbit": {
            "altitude_km": 500.0,
            "period_min": period / 60.0,
            "velocity_km_s": velocity / 1000.0,
            "sso_inclination_deg": inclination,
        },
        "optics": asdict(optics_report),
        "link": asdict(link_report),
        "power": asdict(power_report),
        "mass": asdict(mass_report),
        "budget": asdict(budget_report),
        "revisit": [asdict(item) for item in revisits],
    }


def checks(reports: dict) -> list[tuple[str, bool, str]]:
    o = reports["optics"]
    l = reports["link"]
    p = reports["power"]
    m = reports["mass"]
    b = reports["budget"]
    orb = reports["orbit"]
    rev = reports["revisit"]
    mid_latitude = [r for r in rev if 50.0 <= r["latitude_deg"] <= 60.0]
    mean_revisit = [r["mean_days"] for r in mid_latitude if r["mean_days"] is not None]
    return [
        ("Орбита 500 км, период 90–100 мин", 90.0 <= orb["period_min"] <= 100.0,
         f"{fmt(orb['period_min'], 1)} мин"),
        ("Солнечно-синхронное наклонение 96–99°", 96.0 <= orb["sso_inclination_deg"] <= 99.0,
         f"{fmt(orb['sso_inclination_deg'], 2)}°"),
        ("GSD 2,5 м ±2%", o["gsd_ok"], f"{fmt(o['gsd_m'], 2)} м"),
        ("Полоса захвата ≥18 км", o["swath_ok"], f"{fmt(o['swath_km'], 1)} км"),
        ("Дифракционный предел ≤2,5 м", o["diffraction_ok"], f"{fmt(o['diffraction_gsd_m'], 2)} м"),
        ("Запас радиолинии ≥3 дБ", l["ok"], f"{fmt(l['margin_db'], 1)} дБ"),
        ("Энергобаланс положительный", p["ok"], f"{fmt(p['net_energy_wh'], 1)} Вт·ч/виток"),
        ("Масса ≤14 кг", m["ok"], f"{fmt(m['total_kg'], 2)} кг"),
        ("Бюджет ≤1,13 млн ₽", b["ok"], f"{b['total_rub']:,} ₽".replace(",", " ")),
        ("Средний revisit 50–60° с.ш. ≤4 суток",
         bool(mean_revisit) and max(mean_revisit) <= 4.0,
         f"{fmt(max(mean_revisit) if mean_revisit else None, 1)} сут"),
    ]


def render_markdown(reports: dict) -> str:
    orb = reports["orbit"]
    o = reports["optics"]
    l = reports["link"]
    p = reports["power"]
    m = reports["mass"]
    b = reports["budget"]
    lines: list[str] = []
    lines.append("# Расчёты проекта «УрбанСкан-12U»")
    lines.append("")
    lines.append("Документ генерируется из пакета `analysis`; все исходные допущения — в `constants.py`.")
    lines.append("")
    lines.append("## 1. Орбита")
    lines.append("")
    lines.append("| Параметр | Значение |")
    lines.append("|---|---:|")
    lines.append(f"| Высота, км | {fmt(orb['altitude_km'], 0)} |")
    lines.append(f"| Период, мин | {fmt(orb['period_min'], 1)} |")
    lines.append(f"| Скорость, км/с | {fmt(orb['velocity_km_s'], 2)} |")
    lines.append(f"| Наклонение ССО, ° | {fmt(orb['sso_inclination_deg'], 2)} |")
    lines.append("")
    lines.append("## 2. Оптика")
    lines.append("")
    lines.append("| Параметр | Значение |")
    lines.append("|---|---:|")
    lines.append(f"| Пиксель детектора, мкм | {fmt(c.PIXEL_PITCH_UM, 1)} |")
    lines.append(f"| Фокусное расстояние, м | {fmt(c.FOCAL_LENGTH_M, 2)} |")
    lines.append(f"| Апертура, мм | {fmt(c.APERTURE_M * 1000.0, 0)} |")
    lines.append(f"| GSD, м | {fmt(o['gsd_m'], 2)} |")
    lines.append(f"| Полоса захвата, км | {fmt(o['swath_km'], 1)} |")
    lines.append(f"| Пикселей в строке | {o['pixels']} |")
    lines.append(f"| Дифракционный GSD, м | {fmt(o['diffraction_gsd_m'], 2)} |")
    lines.append(f"| Требуемое фокусное расстояние, м | {fmt(o['required_focal_length_m'], 2)} |")
    lines.append("")
    lines.append("## 3. Периодичность наблюдения")
    lines.append("")
    lines.append("Модель: круговая орбита, J2-прецессия, наведение ±30°; доступ считается по "
                 "большому кругу до цели.")
    lines.append("")
    lines.append("| Цель | Широта | Проходов за 30 сут | Мин., сут | Среднее, сут | Макс., сут |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for r in reports["revisit"]:
        lines.append(
            f"| {r['target']} | {fmt(r['latitude_deg'], 1)} | {r['passes']} | "
            f"{fmt(r['min_days'], 1)} | {fmt(r['mean_days'], 1)} | {fmt(r['max_days'], 1)} |"
        )
    lines.append("")
    lines.append("## 4. Радиолиния X-диапазона")
    lines.append("")
    lines.append("| Параметр | Значение |")
    lines.append("|---|---:|")
    lines.append(f"| Частота, ГГц | {fmt(l['frequency_ghz'], 1)} |")
    lines.append(f"| Мощность передатчика, Вт | {fmt(l['tx_power_w'], 1)} |")
    lines.append(f"| EIRP, дБВт | {fmt(l['eirp_dbw'], 1)} |")
    lines.append(f"| Потери в свободном пространстве, дБ | {fmt(l['fspl_db'], 1)} |")
    lines.append(f"| Усиление наземной антенны, дБи | {fmt(l['rx_gain_dbi'], 1)} |")
    lines.append(f"| Принятая мощность, дБВт | {fmt(l['received_power_dbw'], 1)} |")
    lines.append(f"| C/N0, дБГц | {fmt(l['cn0_db_hz'], 1)} |")
    lines.append(f"| Eb/N0, дБ | {fmt(l['eb_n0_db'], 1)} |")
    lines.append(f"| Запас, дБ | {fmt(l['margin_db'], 1)} |")
    lines.append(f"| Объём за сеанс {l['pass_seconds']} с, ГБ | {fmt(l['pass_volume_gb'], 1)} |")
    lines.append("")
    lines.append("## 5. Энергобаланс")
    lines.append("")
    lines.append("| Параметр | Значение |")
    lines.append("|---|---:|")
    lines.append(f"| Период, мин | {fmt(p['orbit_min'], 1)} |")
    lines.append(f"| Тень, мин | {fmt(p['eclipse_min'], 1)} |")
    lines.append(f"| СБ, Вт | {fmt(p['solar_array_w'], 1)} |")
    lines.append(f"| Средняя нагрузка, Вт | {fmt(p['average_load_w'], 1)} |")
    lines.append(f"| Приход за виток, Вт·ч | {fmt(p['solar_energy_wh'], 1)} |")
    lines.append(f"| Расход за виток, Вт·ч | {fmt(p['load_energy_wh'], 1)} |")
    lines.append(f"| Баланс, Вт·ч | {fmt(p['net_energy_wh'], 1)} |")
    lines.append(f"| Разряд АКБ в тени, % | {fmt(p['depth_of_discharge_pct'], 1)} |")
    lines.append("")
    lines.append("## 6. Масса")
    lines.append("")
    lines.append("| Компонент | Масса, кг |")
    lines.append("|---|---:|")
    for name, value in m["components"]:
        lines.append(f"| {name} | {fmt(value, 2)} |")
    lines.append(f"| **Сухая масса** | **{fmt(m['dry_mass_kg'], 2)}** |")
    lines.append(f"| Резерв {fmt(m['margin_pct'], 0)}% | {fmt(m['margin_kg'], 2)} |")
    lines.append(f"| **Итого** | **{fmt(m['total_kg'], 2)}** |")
    lines.append(f"| Лимит | {fmt(m['limit_kg'], 2)} |")
    lines.append("")
    lines.append("## 7. Бюджет")
    lines.append("")
    lines.append("| Статья | Сумма, ₽ |")
    lines.append("|---|---:|")
    for name, value in b["items"]:
        lines.append(f"| {name} | {value:,} |".replace(",", " "))
    lines.append(f"| **Итого** | **{b['total_rub']:,}** |".replace(",", " "))
    lines.append("")
    lines.append("## 8. Сводка проверок")
    lines.append("")
    lines.append("| Проверка | Результат | Значение |")
    lines.append("|---|---|---:|")
    for name, ok, detail in checks(reports):
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines.append("")
    return "\n".join(lines)


def run_report(root: Path) -> tuple[dict, list[tuple[str, bool, str]]]:
    reports = build_reports()
    root = Path(root)
    docs = root / "docs"
    build = root / "build"
    docs.mkdir(parents=True, exist_ok=True)
    build.mkdir(parents=True, exist_ok=True)
    (docs / "calculations.md").write_text(render_markdown(reports), encoding="utf-8")
    (build / "analysis.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    return reports, checks(reports)
