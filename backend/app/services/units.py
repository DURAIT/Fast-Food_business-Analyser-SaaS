from decimal import Decimal, ROUND_HALF_UP

Money = Decimal

_ALIASES = {
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "ml": "ml",
    "millilitre": "ml",
    "milliliter": "ml",
    "l": "litre",
    "lt": "litre",
    "ltr": "litre",
    "liter": "litre",
    "litre": "litre",
    "liters": "litre",
    "litres": "litre",
    "piece": "piece",
    "pieces": "piece",
    "pcs": "piece",
    "pc": "piece",
    "nos": "piece",
    "egg": "piece",
    "eggs": "piece",
    "cylinder": "cylinder",
    "cylinders": "cylinder",
    "cyl": "cylinder",
}

# Multiply a quantity in `src` by the factor to land in `dst`.
_FACTORS: dict[tuple[str, str], Decimal] = {
    ("g", "g"): Decimal("1"),
    ("kg", "kg"): Decimal("1"),
    ("g", "kg"): Decimal("0.001"),
    ("kg", "g"): Decimal("1000"),
    ("ml", "ml"): Decimal("1"),
    ("litre", "litre"): Decimal("1"),
    ("ml", "litre"): Decimal("0.001"),
    ("litre", "ml"): Decimal("1000"),
    ("piece", "piece"): Decimal("1"),
    ("cylinder", "cylinder"): Decimal("1"),
}


def normalize_unit(unit: str) -> str:
    key = (unit or "").strip().lower()
    if key not in _ALIASES:
        raise ValueError(f"Unknown unit '{unit}'. Use g, kg, ml, litre, piece, or cylinder.")
    return _ALIASES[key]


def can_convert(src: str, dst: str) -> bool:
    try:
        return (normalize_unit(src), normalize_unit(dst)) in _FACTORS
    except ValueError:
        return False


def to_base(quantity: Decimal | float | int | str, src: str, dst: str) -> Decimal:
    factor = _FACTORS.get((normalize_unit(src), normalize_unit(dst)))
    if factor is None:
        raise ValueError(f"Cannot convert {src} into {dst}.")
    return D(quantity) * factor


def D(value: Decimal | float | int | str | None) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def q2(value: Decimal | float | int | str) -> Decimal:
    return D(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q3(value: Decimal | float | int | str) -> Decimal:
    return D(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def q4(value: Decimal | float | int | str) -> Decimal:
    return D(value).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def f2(value: Decimal | float | int | str | None) -> float:
    return float(q2(0 if value is None else value))


def f4(value: Decimal | float | int | str | None) -> float:
    return float(q4(0 if value is None else value))


def f1(value: Decimal | float | int | str | None) -> float:
    if value is None:
        return 0.0
    return float(D(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
