"""Plate prep-cost and margin math.

Food prep cost per plate is the sum of each recipe line converted into the
ingredient's purchase unit, multiplied by that ingredient's average unit cost
(or a what-if override). Gas and packaging are recipe lines, so they sit inside
prep cost instead of being forgotten overhead.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.services.units import D, f1, f2, q2, to_base


@dataclass(frozen=True)
class CostLine:
    ingredient_id: int
    ingredient_name: str
    category: str
    quantity: float
    unit: str
    ingredient_unit: str
    base_quantity: float
    unit_cost: float
    line_cost: float


@dataclass(frozen=True)
class PlateCost:
    prep_cost: float
    selling_price: float
    profit_per_plate: float
    gross_margin_pct: float
    lines: list[CostLine]


def line_cost(quantity: float, unit: str, ingredient_unit: str, unit_cost: float) -> tuple[Decimal, Decimal]:
    base_qty = to_base(quantity, unit, ingredient_unit)
    cost = q2(base_qty * D(unit_cost))
    return base_qty, cost


def gross_margin_pct(selling_price: float, prep_cost: float) -> float:
    price = D(selling_price)
    if price <= 0:
        return 0.0
    return f1((price - D(prep_cost)) / price * Decimal("100"))


def cost_plate(
    selling_price: float,
    lines: list[dict],
    cost_overrides: dict[int, float] | None = None,
) -> PlateCost:
    """`lines` items need ingredient_id, ingredient_name, category, quantity, unit,
    ingredient_unit, and unit_cost (average, before overrides).
    """
    overrides = cost_overrides or {}
    priced: list[CostLine] = []
    total = Decimal("0")
    for line in lines:
        ingredient_id = int(line["ingredient_id"])
        unit_cost = overrides.get(ingredient_id, float(line["unit_cost"]))
        base_qty, cost = line_cost(float(line["quantity"]), line["unit"], line["ingredient_unit"], unit_cost)
        total += cost
        priced.append(
            CostLine(
                ingredient_id=ingredient_id,
                ingredient_name=line["ingredient_name"],
                category=line.get("category") or "",
                quantity=float(line["quantity"]),
                unit=line["unit"],
                ingredient_unit=line["ingredient_unit"],
                base_quantity=float(q2(base_qty)) if base_qty == q2(base_qty) else float(base_qty),
                unit_cost=float(unit_cost),
                line_cost=float(cost),
            )
        )
    prep = q2(total)
    price = q2(selling_price)
    profit = q2(price - prep)
    return PlateCost(
        prep_cost=float(prep),
        selling_price=float(price),
        profit_per_plate=float(profit),
        gross_margin_pct=gross_margin_pct(float(price), float(prep)),
        lines=priced,
    )


def money(value: float | Decimal) -> float:
    return f2(value)
