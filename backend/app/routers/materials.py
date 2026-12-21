from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, scoped
from app.models import Ingredient, Purchase, User
from app.schemas import IngredientIn, IngredientPatch, PurchaseIn
from app.services.clock import today_ist
from app.services.inventory import (
    category_spend,
    delete_purchase,
    get_ingredient,
    ingredient_payload,
    list_purchases,
    low_stock,
    purchase_payload,
    recompute_ingredient,
    record_purchase,
    spend_between,
)
from app.services.units import normalize_unit

router = APIRouter(prefix="/api", tags=["materials"])


@router.get("/ingredients")
def ingredients(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Ingredient)
        .filter(Ingredient.shop_id == user.shop_id, Ingredient.is_active.is_(True))
        .order_by(Ingredient.category, Ingredient.name)
        .all()
    )
    return {"ingredients": [ingredient_payload(row) for row in rows]}


@router.post("/ingredients", status_code=201)
def create_ingredient(body: IngredientIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        unit = normalize_unit(body.unit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    row = Ingredient(
        shop_id=user.shop_id,
        name=body.name.strip(),
        category=body.category.strip(),
        unit=unit,
        opening_stock=body.opening_stock,
        reorder_level=body.reorder_level,
        avg_unit_cost=body.avg_unit_cost,
        latest_unit_cost=body.avg_unit_cost,
        current_stock=body.opening_stock,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An ingredient with this name already exists") from exc
    db.refresh(row)
    return ingredient_payload(row)


@router.patch("/ingredients/{ingredient_id}")
def update_ingredient(
    ingredient_id: int,
    body: IngredientPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = scoped(db, Ingredient, user.shop_id, ingredient_id)
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        row.name = data["name"].strip()
    if "category" in data and data["category"]:
        row.category = data["category"].strip()
    if "reorder_level" in data:
        row.reorder_level = data["reorder_level"]
    if "opening_stock" in data:
        row.opening_stock = data["opening_stock"]
    if "avg_unit_cost" in data:
        has_bills = (
            db.query(Purchase)
            .filter(Purchase.shop_id == user.shop_id, Purchase.ingredient_id == row.id)
            .first()
        )
        if has_bills:
            raise HTTPException(
                status_code=400,
                detail="Average cost comes from purchase bills once you have logged one. Add a new bill instead.",
            )
        row.avg_unit_cost = data["avg_unit_cost"]
        row.latest_unit_cost = data["avg_unit_cost"]
    recompute_ingredient(db, user.shop_id, row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An ingredient with this name already exists") from exc
    db.refresh(row)
    return ingredient_payload(row)


@router.get("/purchases")
def purchases(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
):
    rows = list_purchases(db, user.shop_id, start, end)
    return {"purchases": [purchase_payload(row) for row in rows]}


@router.post("/purchases", status_code=201)
def create_purchase(body: PurchaseIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ingredient = get_ingredient(db, user.shop_id, body.ingredient_id)
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    try:
        purchase = record_purchase(
            db,
            user.shop_id,
            ingredient,
            body.quantity,
            body.unit,
            body.unit_cost,
            body.supplier,
            body.payment_mode,
            body.purchased_on,
            body.notes,
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(purchase)
    db.refresh(ingredient)
    return {"purchase": purchase_payload(purchase), "ingredient": ingredient_payload(ingredient)}


@router.delete("/purchases/{purchase_id}")
def remove_purchase(purchase_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    purchase = scoped(db, Purchase, user.shop_id, purchase_id)
    delete_purchase(db, user.shop_id, purchase)
    db.commit()
    return {"ok": True}


@router.get("/materials/summary")
def materials_summary(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    as_of: date | None = Query(default=None),
):
    day = as_of or today_ist()
    start = day.replace(day=1)
    lows = [ingredient_payload(row) for row in low_stock(db, user.shop_id)]
    return {
        "as_of": day.isoformat(),
        "today_spend": spend_between(db, user.shop_id, day, day),
        "month_spend": spend_between(db, user.shop_id, start, day),
        "by_category": category_spend(db, user.shop_id, start, day),
        "low_stock": lows,
    }
