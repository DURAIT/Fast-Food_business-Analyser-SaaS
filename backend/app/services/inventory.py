"""Stock, weighted-average cost, and purchase ledger.

Average unit cost is the quantity-weighted average of every purchase still on
the books: sum(quantity × unit cost) / sum(quantity), stored via each row's
total. Latest cost is the most recent bill. Stock is opening + purchases −
recipe quantities on plates actually sold. Raw-material spend is not subtracted
again in profit — prep cost of plates sold already carries it.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models import Ingredient, Purchase, RecipeLine, SaleLine
from app.services.units import D, f2, f4, normalize_unit, q2, q3, q4, to_base


def get_ingredient(db: Session, shop_id: int, ingredient_id: int) -> Ingredient | None:
    return (
        db.query(Ingredient)
        .filter(Ingredient.shop_id == shop_id, Ingredient.id == ingredient_id, Ingredient.is_active.is_(True))
        .one_or_none()
    )


def recompute_ingredient(db: Session, shop_id: int, ingredient: Ingredient) -> Ingredient:
    purchases = (
        db.query(Purchase)
        .filter(Purchase.shop_id == shop_id, Purchase.ingredient_id == ingredient.id)
        .order_by(Purchase.purchased_on.asc(), Purchase.id.asc())
        .all()
    )
    purchased_qty = D(0)
    purchased_value = D(0)
    if purchases:
        for row in purchases:
            purchased_qty += D(row.quantity)
            purchased_value += D(row.total_cost)
        ingredient.avg_unit_cost = q4(purchased_value / purchased_qty) if purchased_qty else q4(0)
        latest = max(purchases, key=lambda row: (row.purchased_on, row.id))
        ingredient.latest_unit_cost = q4(latest.unit_cost)
    consumed = _consumed_qty(db, shop_id, ingredient)
    ingredient.current_stock = q3(D(ingredient.opening_stock) + purchased_qty - consumed)
    return ingredient


def recompute_shop(db: Session, shop_id: int) -> None:
    ingredients = db.query(Ingredient).filter(Ingredient.shop_id == shop_id).all()
    for ingredient in ingredients:
        recompute_ingredient(db, shop_id, ingredient)


def _consumed_qty(db: Session, shop_id: int, ingredient: Ingredient):
    lines = (
        db.query(SaleLine, RecipeLine)
        .join(RecipeLine, RecipeLine.menu_item_id == SaleLine.menu_item_id)
        .filter(
            SaleLine.shop_id == shop_id,
            RecipeLine.shop_id == shop_id,
            RecipeLine.ingredient_id == ingredient.id,
        )
        .all()
    )
    total = D(0)
    for sale, recipe in lines:
        total += D(sale.plates) * to_base(recipe.quantity, recipe.unit, ingredient.unit)
    return total


def record_purchase(
    db: Session,
    shop_id: int,
    ingredient: Ingredient,
    quantity: float,
    unit: str,
    unit_cost: float,
    supplier: str,
    payment_mode: str,
    purchased_on: date,
    notes: str,
) -> Purchase:
    base_qty = to_base(quantity, unit, ingredient.unit)
    if base_qty <= 0:
        raise ValueError("Quantity must be greater than zero.")
    total = q2(D(quantity) * D(unit_cost))
    base_unit_cost = q4(D(quantity) * D(unit_cost) / base_qty)
    purchase = Purchase(
        shop_id=shop_id,
        ingredient_id=ingredient.id,
        quantity=q3(base_qty),
        unit=ingredient.unit,
        unit_cost=base_unit_cost,
        total_cost=total,
        supplier=supplier.strip(),
        payment_mode=payment_mode,
        purchased_on=purchased_on,
        notes=notes.strip(),
    )
    db.add(purchase)
    db.flush()
    recompute_ingredient(db, shop_id, ingredient)
    return purchase


def delete_purchase(db: Session, shop_id: int, purchase: Purchase) -> None:
    ingredient = (
        db.query(Ingredient)
        .filter(Ingredient.shop_id == shop_id, Ingredient.id == purchase.ingredient_id)
        .one()
    )
    db.delete(purchase)
    db.flush()
    recompute_ingredient(db, shop_id, ingredient)


def category_spend(db: Session, shop_id: int, start: date, end: date) -> list[dict]:
    rows = (
        db.query(Ingredient.category, func.sum(Purchase.total_cost))
        .join(Purchase, Purchase.ingredient_id == Ingredient.id)
        .filter(
            Purchase.shop_id == shop_id,
            Ingredient.shop_id == shop_id,
            Purchase.purchased_on >= start,
            Purchase.purchased_on <= end,
        )
        .group_by(Ingredient.category)
        .all()
    )
    return [
        {"category": category, "amount": f2(amount or 0)}
        for category, amount in sorted(rows, key=lambda item: float(item[1] or 0), reverse=True)
    ]


def spend_between(db: Session, shop_id: int, start: date, end: date) -> float:
    total = (
        db.query(func.sum(Purchase.total_cost))
        .filter(
            Purchase.shop_id == shop_id,
            Purchase.purchased_on >= start,
            Purchase.purchased_on <= end,
        )
        .scalar()
    )
    return f2(total or 0)


def spend_by_day(db: Session, shop_id: int, start: date, end: date) -> dict[date, float]:
    rows = (
        db.query(Purchase.purchased_on, func.sum(Purchase.total_cost))
        .filter(
            Purchase.shop_id == shop_id,
            Purchase.purchased_on >= start,
            Purchase.purchased_on <= end,
        )
        .group_by(Purchase.purchased_on)
        .all()
    )
    return {day: f2(amount or 0) for day, amount in rows}


def low_stock(db: Session, shop_id: int) -> list[Ingredient]:
    rows = (
        db.query(Ingredient)
        .filter(Ingredient.shop_id == shop_id, Ingredient.is_active.is_(True))
        .order_by(Ingredient.category, Ingredient.name)
        .all()
    )
    return [row for row in rows if D(row.current_stock) <= D(row.reorder_level)]


def list_purchases(db: Session, shop_id: int, start: date | None, end: date | None) -> list[Purchase]:
    query = (
        db.query(Purchase)
        .options(joinedload(Purchase.ingredient))
        .filter(Purchase.shop_id == shop_id)
        .order_by(Purchase.purchased_on.desc(), Purchase.id.desc())
    )
    if start:
        query = query.filter(Purchase.purchased_on >= start)
    if end:
        query = query.filter(Purchase.purchased_on <= end)
    return query.limit(400).all()


def ingredient_payload(ingredient: Ingredient) -> dict:
    stock = float(q3(ingredient.current_stock))
    reorder = float(q3(ingredient.reorder_level))
    return {
        "id": ingredient.id,
        "name": ingredient.name,
        "category": ingredient.category,
        "unit": ingredient.unit,
        "opening_stock": float(q3(ingredient.opening_stock)),
        "reorder_level": reorder,
        "avg_unit_cost": f4(ingredient.avg_unit_cost),
        "latest_unit_cost": f4(ingredient.latest_unit_cost),
        "current_stock": stock,
        "is_low": D(ingredient.current_stock) <= D(ingredient.reorder_level),
        "cost_spike": _spike(ingredient),
    }


def _spike(ingredient: Ingredient) -> bool:
    avg = D(ingredient.avg_unit_cost)
    latest = D(ingredient.latest_unit_cost)
    if avg <= 0 or latest <= 0:
        return False
    return latest > avg * D("1.08")


def purchase_payload(purchase: Purchase) -> dict:
    return {
        "id": purchase.id,
        "ingredient_id": purchase.ingredient_id,
        "ingredient_name": purchase.ingredient.name if purchase.ingredient else "",
        "category": purchase.ingredient.category if purchase.ingredient else "",
        "quantity": float(q3(purchase.quantity)),
        "unit": purchase.unit,
        "unit_cost": f4(purchase.unit_cost),
        "total_cost": f2(purchase.total_cost),
        "supplier": purchase.supplier,
        "payment_mode": purchase.payment_mode,
        "purchased_on": purchase.purchased_on.isoformat(),
        "notes": purchase.notes,
    }


def normalize_purchase_unit(unit: str) -> str:
    return normalize_unit(unit)
