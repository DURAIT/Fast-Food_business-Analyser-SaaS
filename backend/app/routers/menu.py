from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, scoped
from app.models import MenuItem, User
from app.schemas import MenuIn, MenuPatch, RecipePut, WhatIfIn
from app.services.clock import today_ist
from app.services.costing import cost_plate
from app.services.menu_board import menu_payload, plate_for_item, recipe_inputs, replace_recipe
from app.services.metrics import active_menu, dish_totals
from app.services.units import D, f2, q2

router = APIRouter(prefix="/api/menu", tags=["menu"])


@router.get("")
def list_menu(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(MenuItem)
        .filter(MenuItem.shop_id == user.shop_id)
        .order_by(MenuItem.is_active.desc(), MenuItem.name)
        .all()
    )
    return {"items": [menu_payload(db, user.shop_id, row) for row in rows]}


@router.post("", status_code=201)
def create_item(body: MenuIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = MenuItem(
        shop_id=user.shop_id,
        name=body.name.strip(),
        category=body.category.strip() or "other",
        selling_price=body.selling_price,
        description=body.description.strip(),
        is_active=True,
        is_sample_price=False,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A dish with this name already exists") from exc
    db.refresh(item)
    return menu_payload(db, user.shop_id, item)


@router.post("/what-if")
def what_if(body: WhatIfIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for value in list(body.ingredient_costs.values()) + list(body.selling_prices.values()):
        if value < 0:
            raise HTTPException(status_code=400, detail="Prices cannot be negative")
    as_of = body.as_of or today_ist()
    start = as_of - timedelta(days=29)
    volume = {row["menu_item_id"]: row["plates"] for row in dish_totals(db, user.shop_id, start, as_of)}
    dishes = []
    now_profit = D(0)
    next_profit = D(0)
    for item in active_menu(db, user.shop_id):
        inputs = recipe_inputs(db, user.shop_id, item.id)
        current = cost_plate(float(item.selling_price or 0), inputs)
        new_price = body.selling_prices.get(item.id, float(item.selling_price or 0))
        proposed = cost_plate(new_price, inputs, body.ingredient_costs)
        plates = int(volume.get(item.id, 0))
        now_profit += D(plates) * D(current.profit_per_plate)
        next_profit += D(plates) * D(proposed.profit_per_plate)
        dishes.append(
            {
                "menu_item_id": item.id,
                "name": item.name,
                "plates_30d": plates,
                "selling_price": current.selling_price,
                "new_selling_price": proposed.selling_price,
                "prep_cost": current.prep_cost,
                "new_prep_cost": proposed.prep_cost,
                "profit_per_plate": current.profit_per_plate,
                "new_profit_per_plate": proposed.profit_per_plate,
                "gross_margin_pct": current.gross_margin_pct,
                "new_gross_margin_pct": proposed.gross_margin_pct,
            }
        )
    return {
        "as_of": as_of.isoformat(),
        "basis": "Plates from the last 30 days, priced with the current recipe and your what-if costs.",
        "dishes": dishes,
        "profit_30d_now": f2(now_profit),
        "profit_30d_if": f2(next_profit),
        "profit_delta": f2(q2(next_profit - now_profit)),
    }


@router.patch("/{item_id}")
def update_item(
    item_id: int,
    body: MenuPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = scoped(db, MenuItem, user.shop_id, item_id)
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        item.name = data["name"].strip()
    if "category" in data and data["category"]:
        item.category = data["category"].strip()
    if "description" in data:
        item.description = data["description"].strip()
    if "is_active" in data:
        item.is_active = data["is_active"]
    if "selling_price" in data:
        item.selling_price = data["selling_price"]
        item.is_sample_price = False
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A dish with this name already exists") from exc
    db.refresh(item)
    return menu_payload(db, user.shop_id, item)


@router.delete("/{item_id}")
def archive_item(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = scoped(db, MenuItem, user.shop_id, item_id)
    item.is_active = False
    db.commit()
    return {"ok": True}


@router.put("/{item_id}/recipe")
def put_recipe(
    item_id: int,
    body: RecipePut,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = scoped(db, MenuItem, user.shop_id, item_id)
    try:
        replace_recipe(db, user.shop_id, item, body.lines)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(item)
    return menu_payload(db, user.shop_id, item)


@router.get("/{item_id}/costing")
def costing(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = scoped(db, MenuItem, user.shop_id, item_id)
    plate = plate_for_item(db, user.shop_id, item)
    return {
        "menu_item_id": item.id,
        "name": item.name,
        "selling_price": plate.selling_price,
        "prep_cost": plate.prep_cost,
        "profit_per_plate": plate.profit_per_plate,
        "gross_margin_pct": plate.gross_margin_pct,
    }
