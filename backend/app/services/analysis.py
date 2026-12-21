"""Build the advisor's Analysis from one shop's rows only."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models import Competitor, Ingredient, MenuItem, Shop
from app.services.advisor import Analysis, CompetitorSnap, DishSnap, IngredientSnap, RecipeBit
from app.services.menu_board import recipe_inputs
from app.services.costing import cost_plate
from app.services.metrics import plates_by_channel_between, series
from app.services.units import D, f2, to_base


def load_analysis(db: Session, shop: Shop, as_of: date) -> Analysis:
    start = as_of - timedelta(days=29)
    points = series(db, shop.id, as_of, 30)
    turnover = f2(sum(D(point["turnover"]) for point in points))
    net = f2(sum(D(point["net_profit"]) for point in points))
    channels = plates_by_channel_between(db, shop.id, start, as_of)
    total_plates = sum(channels.values())

    from app.services.metrics import dish_totals

    totals = {row["menu_item_id"]: row for row in dish_totals(db, shop.id, start, as_of)}
    dishes: list[DishSnap] = []
    items = (
        db.query(MenuItem)
        .filter(MenuItem.shop_id == shop.id, MenuItem.is_active.is_(True))
        .all()
    )
    for item in items:
        inputs = recipe_inputs(db, shop.id, item.id)
        plate = cost_plate(float(item.selling_price or 0), inputs)
        bits = []
        for line in inputs:
            base_qty = float(to_base(line["quantity"], line["unit"], line["ingredient_unit"]))
            bits.append(RecipeBit(ingredient=line["ingredient_name"], base_quantity=base_qty, unit=line["ingredient_unit"]))
        dishes.append(
            DishSnap(
                name=item.name,
                selling_price=float(item.selling_price or 0),
                prep_cost=plate.prep_cost,
                plates_30d=int(totals.get(item.id, {}).get("plates", 0)),
                recipe=bits,
            )
        )

    competitors = (
        db.query(Competitor)
        .filter(Competitor.shop_id == shop.id)
        .all()
    )
    ingredients = db.query(Ingredient).filter(Ingredient.shop_id == shop.id, Ingredient.is_active.is_(True)).all()
    usage: dict[str, float] = {}
    for dish in dishes:
        for bit in dish.recipe:
            usage[bit.ingredient] = usage.get(bit.ingredient, 0) + bit.base_quantity * dish.plates_30d

    return Analysis(
        shop_name=shop.name,
        city=shop.city or "",
        review_count=shop.google_review_count,
        rating=shop.google_rating,
        opening_hours=shop.opening_hours or "",
        maps_url=shop.maps_url or "",
        whatsapp_number=shop.whatsapp_number or "",
        dishes=dishes,
        competitors=[
            CompetitorSnap(
                name=row.name,
                opening_hours=row.opening_hours or "",
                review_count=row.review_count,
                rating=row.rating,
            )
            for row in competitors
        ],
        ingredients=[
            IngredientSnap(
                name=row.name,
                unit=row.unit,
                avg_unit_cost=float(row.avg_unit_cost or 0),
                latest_unit_cost=float(row.latest_unit_cost or 0),
                current_stock=float(row.current_stock or 0),
                reorder_level=float(row.reorder_level or 0),
                used_base_qty_30d=usage.get(row.name, 0),
            )
            for row in ingredients
        ],
        turnover_30d=turnover,
        net_profit_30d=net,
        whatsapp_plates_30d=channels.get("whatsapp", 0),
        total_plates_30d=total_plates,
    )
