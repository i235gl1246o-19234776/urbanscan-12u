"""Project cost budget."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from . import constants as c


ITEMS = [
    ("Оптико-электронный модуль", 420_000),
    ("Электроника и радиолиния", 230_000),
    ("Конструкция и СБ", 180_000),
    ("Датчики и приводы", 120_000),
    ("Испытания и расходники", 80_000),
    ("Резерв 10%", 100_000),
]


@dataclass(frozen=True)
class BudgetReport:
    items: list[tuple[str, int]]
    total_rub: int
    limit_rub: int
    reserve_rub: int
    ok: bool


def budget_report() -> BudgetReport:
    total = sum(amount for _, amount in ITEMS)
    reserve = dict(ITEMS).get("Резерв 10%", 0)
    return BudgetReport(
        items=ITEMS,
        total_rub=total,
        limit_rub=c.BUDGET_LIMIT_RUB,
        reserve_rub=reserve,
        ok=total <= c.BUDGET_LIMIT_RUB,
    )


def as_dict(report: BudgetReport) -> dict:
    return asdict(report)
