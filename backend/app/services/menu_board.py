from sqlalchemy.orm import Session, joinedload

from app.models import MenuItem, RecipeLine
from app.services.costing import PlateCost, cost_plate
from app.services.inventory import get_ingredient
from app.services.units import normalize_unit, can_convert


def recipe_inputs(db: Session, shop_id: int, menu_item_id: int) -> list[dict]:
    rows = (
        db.query(RecipeLine)
        .options(joinedload(RecipeLine.ingredient))
        .filter(RecipeLine.shop_id == shop_id, RecipeLine.menu_item_id == menu_item_id)
        .all()
    )
    payload = []
    for row in rows:
        ingredient = row.ingredient
        if ingredient is None or ingredient.shop_id != shop_id:
            continue
        payload.append(
            {
                "id": row.id,
                "ingredient_id": ingredient.id,
                "ingredient_name": ingredient.name,
                "category": ingredient.category,
                "quantity": float(row.quantity),
                "unit": row.unit,
                "ingredient_unit": ingredient.unit,
                "unit_cost": float(ingredient.avg_unit_cost or 0),
            }
        )
    return payload


def plate_for_item(
    db: Session,
    shop_id: int,
    item: MenuItem,
    cost_overrides: dict[int, float] | None = None,
    selling_price: float | None = None,
) -> PlateCost:
    return cost_plate(
        float(item.selling_price or 0) if selling_price is None else selling_price,
        recipe_inputs(db, shop_id, item.id),
        cost_overrides,
    )


def replace_recipe(db: Session, shop_id: int, item: MenuItem, lines: list) -> None:
    seen: set[int] = set()
    cleaned = []
    for line in lines:
        if line.ingredient_id in seen:
            raise ValueError("Each ingredient can appear once in a recipe.")
        seen.add(line.ingredient_id)
        ingredient = get_ingredient(db, shop_id, line.ingredient_id)
        if ingredient is None:
            raise ValueError("Ingredient not found in this shop.")
        try:
            unit = normalize_unit(line.unit)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        if not can_convert(unit, ingredient.unit):
            raise ValueError(f"Cannot convert {unit} of {ingredient.name} into {ingredient.unit}.")
        cleaned.append((ingredient, line, unit))
    db.query(RecipeLine).filter(RecipeLine.shop_id == shop_id, RecipeLine.menu_item_id == item.id).delete(
        synchronize_session=False
    )
    db.flush()
    for ingredient, line, unit in cleaned:
        db.add(
            RecipeLine(
                shop_id=shop_id,
                menu_item_id=item.id,
                ingredient_id=ingredient.id,
                quantity=line.quantity,
                unit=unit,
            )
        )
    db.flush()


def menu_payload(db: Session, shop_id: int, item: MenuItem) -> dict:
    inputs = recipe_inputs(db, shop_id, item.id)
    plate = cost_plate(float(item.selling_price or 0), inputs)
    by_ingredient = {row["ingredient_id"]: row for row in inputs}
    recipe = []
    for priced in plate.lines:
        source = by_ingredient.get(priced.ingredient_id, {})
        recipe.append(
            {
                "id": source.get("id"),
                "ingredient_id": priced.ingredient_id,
                "ingredient_name": priced.ingredient_name,
                "category": priced.category,
                "quantity": priced.quantity,
                "unit": priced.unit,
                "ingredient_unit": priced.ingredient_unit,
                "unit_cost": priced.unit_cost,
                "base_quantity": priced.base_quantity,
                "line_cost": priced.line_cost,
            }
        )
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "selling_price": float(item.selling_price or 0),
        "description": item.description,
        "is_active": item.is_active,
        "is_sample_price": item.is_sample_price,
        "prep_cost": plate.prep_cost,
        "profit_per_plate": plate.profit_per_plate,
        "gross_margin_pct": plate.gross_margin_pct,
        "recipe": recipe,
    }
