"""Daily and monthly books.

Turnover and prep cost come from the prices and prep costs snapshotted on each
sale line, so later ingredient bills do not rewrite a day you already closed.
Net profit = turnover − food prep cost − operating expenses.
Raw-material purchases are reported beside that, and are not deducted again.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session, joinedload

from app.models import Expense, MenuItem, SaleLine
from app.services.inventory import spend_between, spend_by_day
from app.services.units import D, f1, f2, q2


CHANNELS = ("dine_in", "parcel", "whatsapp")
EXPENSE_CATEGORIES = ("staff", "rent", "electricity", "misc")


def day_pnl(db: Session, shop_id: int, day: date) -> dict:
    sales = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date == day)
        .all()
    )
    expenses = (
        db.query(Expense)
        .filter(Expense.shop_id == shop_id, Expense.expense_date == day)
        .all()
    )
    return _combine(day, sales, expenses, spend_between(db, shop_id, day, day))


def series(db: Session, shop_id: int, end: date, days: int = 30) -> list[dict]:
    start = end - timedelta(days=days - 1)
    sales = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date >= start, SaleLine.sale_date <= end)
        .all()
    )
    expenses = (
        db.query(Expense)
        .filter(Expense.shop_id == shop_id, Expense.expense_date >= start, Expense.expense_date <= end)
        .all()
    )
    by_day_sales: dict[date, list] = defaultdict(list)
    by_day_exp: dict[date, list] = defaultdict(list)
    for row in sales:
        by_day_sales[row.sale_date].append(row)
    for row in expenses:
        by_day_exp[row.expense_date].append(row)
    raw_by_day = spend_by_day(db, shop_id, start, end)
    points = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        points.append(_combine(day, by_day_sales.get(day, []), by_day_exp.get(day, []), raw_by_day.get(day, 0)))
    return points


def month_ledger(db: Session, shop_id: int, year: int, month: int, as_of: date | None = None) -> dict:
    last = calendar.monthrange(year, month)[1]
    start = date(year, month, 1)
    end = date(year, month, last)
    sales = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date >= start, SaleLine.sale_date <= end)
        .all()
    )
    expenses = (
        db.query(Expense)
        .filter(Expense.shop_id == shop_id, Expense.expense_date >= start, Expense.expense_date <= end)
        .all()
    )
    by_day_sales: dict[date, list] = defaultdict(list)
    by_day_exp: dict[date, list] = defaultdict(list)
    for row in sales:
        by_day_sales[row.sale_date].append(row)
    for row in expenses:
        by_day_exp[row.expense_date].append(row)
    raw_by_day = spend_by_day(db, shop_id, start, end)
    days = []
    for day_number in range(1, last + 1):
        day = date(year, month, day_number)
        days.append(
            _combine(
                day,
                by_day_sales.get(day, []),
                by_day_exp.get(day, []),
                raw_by_day.get(day, 0),
            )
        )
    if as_of and as_of.year == year and as_of.month == month:
        elapsed_days = [row for row in days if date.fromisoformat(row["date"]) <= as_of]
        elapsed = as_of.day
    elif as_of and date(year, month, 1) > as_of:
        elapsed_days = []
        elapsed = 0
    else:
        elapsed_days = days
        elapsed = last
    turnover = q2(sum(D(row["turnover"]) for row in elapsed_days))
    prep = q2(sum(D(row["prep_cost"]) for row in elapsed_days))
    opex = q2(sum(D(row["operating_expenses"]) for row in elapsed_days))
    raw = q2(sum(D(row["raw_material_spend"]) for row in elapsed_days))
    net = q2(turnover - prep - opex)
    projection = q2(turnover / D(elapsed) * D(last)) if elapsed else q2(0)
    return {
        "year": year,
        "month": month,
        "label": start.strftime("%b %Y"),
        "days_in_month": last,
        "days_elapsed": elapsed,
        "days": days,
        "turnover": f2(turnover),
        "prep_cost": f2(prep),
        "operating_expenses": f2(opex),
        "raw_material_spend": f2(raw),
        "net_profit": f2(net),
        "net_margin_pct": _margin(net, turnover),
        "projection_turnover": f2(projection),
        "projection_net_profit": f2(net / D(elapsed) * D(last)) if elapsed else 0.0,
    }


def dish_totals(db: Session, shop_id: int, start: date, end: date) -> list[dict]:
    sales = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date >= start, SaleLine.sale_date <= end)
        .all()
    )
    bucket: dict[int, dict] = {}
    for row in sales:
        item = bucket.setdefault(
            row.menu_item_id,
            {
                "menu_item_id": row.menu_item_id,
                "name": row.menu_item.name if row.menu_item else "Dish",
                "plates": 0,
                "turnover": D(0),
                "prep_cost": D(0),
            },
        )
        item["plates"] += row.plates
        item["turnover"] += D(row.plates) * D(row.unit_price)
        item["prep_cost"] += D(row.plates) * D(row.unit_prep_cost)
    dishes = []
    for item in bucket.values():
        turnover = q2(item["turnover"])
        prep = q2(item["prep_cost"])
        profit = q2(turnover - prep)
        plates = item["plates"]
        dishes.append(
            {
                "menu_item_id": item["menu_item_id"],
                "name": item["name"],
                "plates": plates,
                "turnover": f2(turnover),
                "prep_cost": f2(prep),
                "profit": f2(profit),
                "margin_pct": _margin(profit, turnover),
                "profit_per_plate": f2(profit / D(plates)) if plates else 0.0,
            }
        )
    dishes.sort(key=lambda row: row["profit"], reverse=True)
    return dishes


def top_dish(dishes: list[dict]) -> dict | None:
    if not dishes:
        return None
    ranked = sorted(dishes, key=lambda row: (row["turnover"], row["plates"], row["name"]), reverse=True)
    best = ranked[0]
    if best["plates"] <= 0:
        return None
    return {"name": best["name"], "plates": best["plates"], "turnover": best["turnover"]}


def channel_plates(db: Session, shop_id: int, day: date) -> dict[str, int]:
    counts = {channel: 0 for channel in CHANNELS}
    rows = db.query(SaleLine).filter(SaleLine.shop_id == shop_id, SaleLine.sale_date == day).all()
    for row in rows:
        if row.channel in counts:
            counts[row.channel] += row.plates
    return counts


def plates_by_channel_between(db: Session, shop_id: int, start: date, end: date) -> dict[str, int]:
    counts = {channel: 0 for channel in CHANNELS}
    rows = (
        db.query(SaleLine)
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date >= start, SaleLine.sale_date <= end)
        .all()
    )
    for row in rows:
        if row.channel in counts:
            counts[row.channel] += int(row.plates)
    return counts


def _combine(day: date, sales: list[SaleLine], expenses: list[Expense], raw_spend: float) -> dict:
    turnover = q2(sum(D(row.plates) * D(row.unit_price) for row in sales))
    prep = q2(sum(D(row.plates) * D(row.unit_prep_cost) for row in sales))
    opex = q2(sum(D(row.amount) for row in expenses))
    net = q2(turnover - prep - opex)
    dish_plates: dict[str, int] = defaultdict(int)
    dish_turnover: dict[str, Decimal] = defaultdict(lambda: D(0))
    for row in sales:
        name = row.menu_item.name if row.menu_item else "Dish"
        dish_plates[name] += row.plates
        dish_turnover[name] += D(row.plates) * D(row.unit_price)
    top = None
    if dish_plates:
        name = max(dish_plates, key=lambda key: (dish_turnover[key], dish_plates[key], key))
        if dish_plates[name] > 0:
            top = {"name": name, "plates": dish_plates[name], "turnover": f2(dish_turnover[name])}
    expense_map = {row.category: f2(row.amount) for row in expenses}
    return {
        "date": day.isoformat(),
        "turnover": f2(turnover),
        "prep_cost": f2(prep),
        "operating_expenses": f2(opex),
        "raw_material_spend": f2(raw_spend),
        "net_profit": f2(net),
        "net_margin_pct": _margin(net, turnover),
        "plates": int(sum(row.plates for row in sales)),
        "top_dish": top,
        "expenses": {category: expense_map.get(category, 0.0) for category in EXPENSE_CATEGORIES},
    }


def _margin(net, turnover) -> float:
    if D(turnover) <= 0:
        return 0.0
    return f1(D(net) / D(turnover) * D(100))


def active_menu(db: Session, shop_id: int) -> list[MenuItem]:
    return (
        db.query(MenuItem)
        .filter(MenuItem.shop_id == shop_id, MenuItem.is_active.is_(True))
        .order_by(MenuItem.name)
        .all()
    )
