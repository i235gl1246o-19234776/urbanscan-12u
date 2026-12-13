"""Mass budget for the 12U engineering model."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from . import constants as c


COMPONENTS = [
    ("Конструкция 12U, крепёж", 2.20),
    ("Оптико-электронный модуль", 3.10),
    ("Детектор и электроника ПН", 1.40),
    ("Бортовой компьютер", 0.60),
    ("СБ, АКБ, кабельная сеть", 2.40),
    ("ADCS: датчики, маховики", 1.20),
    ("X-band радиокомплекс и антенна", 0.90),
    ("Тепловая защита, покрытия", 0.50),
    ("Крепёж, ЗИП, прочее", 0.60),
]


@dataclass(frozen=True)
class MassReport:
    components: list[tuple[str, float]]
    dry_mass_kg: float
    margin_pct: float
    margin_kg: float
    total_kg: float
    limit_kg: float
    ok: bool


def mass_report(margin_pct: float = 4.0) -> MassReport:
    dry = sum(mass for _, mass in COMPONENTS)
    margin = dry * margin_pct / 100.0
    total = dry + margin
    return MassReport(
        components=COMPONENTS,
        dry_mass_kg=dry,
        margin_pct=margin_pct,
        margin_kg=margin,
        total_kg=total,
        limit_kg=c.MASS_LIMIT_KG,
        ok=total <= c.MASS_LIMIT_KG,
    )


def as_dict(report: MassReport) -> dict:
    return asdict(report)
