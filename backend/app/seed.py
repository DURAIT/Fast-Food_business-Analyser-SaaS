import random
from datetime import timedelta

from sqlalchemy.orm import Session

from app.auth import hash_password
from app.data.market import (
    FASTFOOD_INGREDIENTS,
    FASTFOOD_MENU,
    FASTFOOD_RECIPES,
    SALEM_COMPETITORS,
    SALT_AND_PEPPER,
    SALT_PURCHASE_PLAN,
    SAMPLE_PRICE_COMPARISONS,
)
from app.models import (
    Competitor,
    CompetitorPrice,
    Expense,
    Ingredient,
    MenuItem,
    RecipeLine,
    SaleLine,
    Shop,
    User,
)
from app.services.clock import today_ist
from app.services.inventory import recompute_shop, record_purchase
from app.services.menu_board import plate_for_item
from app.services.units import D, q2

FLAGSHIP_EMAIL = "owner@saltandpepper.example"
FLAGSHIP_PASSWORD = "SaltPepper123"
SECOND_EMAIL = "owner@coastalbites.example"
SECOND_PASSWORD = "CoastalBites123"


def seed_database(db: Session) -> None:
    existing = db.query(User).filter(User.email == FLAGSHIP_EMAIL).one_or_none()
    if existing:
        return
    rng = random.Random(636001)
    flagship = _shop_from(SALT_AND_PEPPER)
    db.add(flagship)
    db.flush()
    db.add(_owner(flagship, FLAGSHIP_EMAIL, FLAGSHIP_PASSWORD, "Salt & Pepper owner"))
    ingredients = _ingredients(db, flagship, FASTFOOD_INGREDIENTS, with_sample_cost=False)
    menu = _menu(db, flagship, FASTFOOD_MENU, FASTFOOD_RECIPES, ingredients, sample_prices=True)
    _simulate(
        db,
        flagship,
        ingredients,
        menu,
        SALT_PURCHASE_PLAN,
        _salt_demand,
        _salt_expenses,
        rng,
        spike=("Chicken", 310),
    )
    _competitors(db, flagship, SALEM_COMPETITORS, SAMPLE_PRICE_COMPARISONS)

    coastal = _shop_from(
        {
            "name": "Coastal Bites",
            "address": "Sample address, Besant Nagar, Chennai, Tamil Nadu 600090",
            "locality": "Besant Nagar",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pincode": "600090",
            "latitude": None,
            "longitude": None,
            "maps_url": "",
            "google_rating": None,
            "google_review_count": 12,
            "whatsapp_number": "+91 9800000000",
            "opening_hours": "11 AM–10 PM",
            "profile_source": "sample",
            "books_are_sample": True,
            "market_key": "generic",
        }
    )
    db.add(coastal)
    db.flush()
    db.add(_owner(coastal, SECOND_EMAIL, SECOND_PASSWORD, "Coastal owner"))
    coastal_ingredients_spec = [
        {"name": "Fish", "category": "Fish", "unit": "kg", "reorder_level": 1.5, "sample_cost": 320},
        {"name": "Rice", "category": "Rice", "unit": "kg", "reorder_level": 6, "sample_cost": 54},
        {"name": "Eggs", "category": "Eggs", "unit": "piece", "reorder_level": 24, "sample_cost": 7},
        {"name": "Cooking Oil", "category": "Cooking Oil", "unit": "litre", "reorder_level": 2, "sample_cost": 160},
        {"name": "Spices/Masala", "category": "Spices/Masala", "unit": "kg", "reorder_level": 0.3, "sample_cost": 400},
        {"name": "Packaging", "category": "Packaging", "unit": "piece", "reorder_level": 30, "sample_cost": 2.5},
    ]
    coastal_menu = [
        {
            "name": "Fish Fry",
            "category": "fry",
            "selling_price": 220,
            "description": "Sample plate for the second tenant. Not a real menu.",
        },
        {
            "name": "Egg Fried Rice",
            "category": "rice",
            "selling_price": 120,
            "description": "Sample plate for the second tenant.",
        },
    ]
    coastal_recipes = {
        "Fish Fry": [
            ("Fish", 150, "g"),
            ("Cooking Oil", 25, "ml"),
            ("Spices/Masala", 8, "g"),
            ("Packaging", 0.5, "piece"),
        ],
        "Egg Fried Rice": [
            ("Rice", 80, "g"),
            ("Eggs", 1.5, "piece"),
            ("Cooking Oil", 12, "ml"),
            ("Spices/Masala", 5, "g"),
            ("Packaging", 0.6, "piece"),
        ],
    }
    coastal_plan = [
        (3, 0, "Fish", 4, 320, "Sample fish market", "cash"),
        (7, 1, "Rice", 15, 54, "Sample rice shop", "upi"),
        (4, 0, "Eggs", 60, 7, "Sample egg vendor", "cash"),
        (8, 2, "Cooking Oil", 4, 160, "Sample oil agency", "upi"),
        (12, 3, "Spices/Masala", 0.8, 400, "Sample masala shop", "cash"),
        (10, 2, "Packaging", 150, 2.5, "Sample packaging", "upi"),
    ]
    c_ings = _ingredients(db, coastal, coastal_ingredients_spec, with_sample_cost=False)
    c_menu = _menu(db, coastal, coastal_menu, coastal_recipes, c_ings, sample_prices=True)
    _simulate(db, coastal, c_ings, c_menu, coastal_plan, _coastal_demand, _coastal_expenses, rng, spike=None)
    _competitors(
        db,
        coastal,
        [
            {
                "name": "Besant Nagar Snacks Corner",
                "address": "Sample listing, Besant Nagar, Chennai",
                "area": "Besant Nagar",
                "rating": 4.1,
                "review_count": 86,
                "opening_hours": "11 AM–11 PM",
                "focus_items": "Fast food",
                "source": "sample",
                "notes": "Invented so this second tenant is not empty. Not a Google listing.",
            }
        ],
        [],
    )
    db.commit()


def apply_starter_menu(db: Session, shop: Shop) -> None:
    """Three sample plates and their ingredients, with sample costs until a real bill is logged."""
    ingredients = _ingredients(db, shop, FASTFOOD_INGREDIENTS, with_sample_cost=True)
    _menu(db, shop, FASTFOOD_MENU, FASTFOOD_RECIPES, ingredients, sample_prices=True)


def _shop_from(spec: dict) -> Shop:
    return Shop(**spec)


def _owner(shop: Shop, email: str, password: str, full_name: str) -> User:
    return User(
        shop_id=shop.id,
        email=email.lower(),
        password_hash=hash_password(password),
        full_name=full_name,
        role="owner",
        two_factor_enabled=False,
        recovery_email_verified=False,
    )


def _ingredients(db: Session, shop: Shop, specs: list[dict], with_sample_cost: bool) -> dict[str, Ingredient]:
    rows: dict[str, Ingredient] = {}
    for spec in specs:
        cost = spec["sample_cost"] if with_sample_cost else 0
        row = Ingredient(
            shop_id=shop.id,
            name=spec["name"],
            category=spec["category"],
            unit=spec["unit"],
            opening_stock=0,
            reorder_level=spec["reorder_level"],
            avg_unit_cost=cost,
            latest_unit_cost=cost,
            current_stock=0,
        )
        db.add(row)
        rows[spec["name"]] = row
    db.flush()
    return rows


def _menu(db, shop, menu_spec, recipes, ingredients, sample_prices: bool) -> dict[str, MenuItem]:
    items: dict[str, MenuItem] = {}
    for spec in menu_spec:
        item = MenuItem(
            shop_id=shop.id,
            name=spec["name"],
            category=spec["category"],
            selling_price=spec["selling_price"],
            description=spec["description"],
            is_active=True,
            is_sample_price=sample_prices,
        )
        db.add(item)
        db.flush()
        for name, quantity, unit in recipes[spec["name"]]:
            db.add(
                RecipeLine(
                    shop_id=shop.id,
                    menu_item_id=item.id,
                    ingredient_id=ingredients[name].id,
                    quantity=quantity,
                    unit=unit,
                )
            )
        items[spec["name"]] = item
    db.flush()
    return items


def _competitors(db, shop, rows, prices) -> None:
    by_name: dict[str, Competitor] = {}
    for row in rows:
        competitor = Competitor(shop_id=shop.id, **row)
        db.add(competitor)
        db.flush()
        by_name[competitor.name] = competitor
    for price in prices:
        db.add(
            CompetitorPrice(
                shop_id=shop.id,
                competitor_id=by_name[price["competitor"]].id,
                item_name=price["item_name"],
                their_price=price["their_price"],
                our_price=price["our_price"],
                is_sample=True,
                notes=price["notes"],
            )
        )
    db.flush()


def _simulate(db, shop, ingredients, menu, plan, demand_fn, expense_fn, rng: random.Random, spike) -> None:
    as_of = today_ist()
    dates = [as_of - timedelta(days=offset) for offset in range(29, -1, -1)]
    last_index = len(dates) - 1
    for index, day in enumerate(dates):
        for interval, offset, name, quantity, cost, supplier, mode in plan:
            if index < offset or (index - offset) % interval != 0:
                continue
            unit_cost = cost
            note = "Sample purchase for the demo books. Replace with the real bill."
            if spike and name == spike[0] and index == _last_scheduled(last_index, interval, offset):
                unit_cost = spike[1]
                note = "Sample bill showing a price spike versus earlier purchases. Edit or delete it."
            else:
                unit_cost = _wobble(rng, cost)
            record_purchase(
                db,
                shop.id,
                ingredients[name],
                quantity,
                ingredients[name].unit,
                unit_cost,
                supplier,
                mode,
                day,
                note,
            )
        for dish_name, channels in demand_fn(day, rng).items():
            item = menu[dish_name]
            plate = plate_for_item(db, shop.id, item)
            for channel, plates in zip(("dine_in", "parcel", "whatsapp"), channels):
                if plates <= 0:
                    continue
                db.add(
                    SaleLine(
                        shop_id=shop.id,
                        sale_date=day,
                        menu_item_id=item.id,
                        channel=channel,
                        plates=int(plates),
                        unit_price=item.selling_price,
                        unit_prep_cost=plate.prep_cost,
                    )
                )
        for category, amount in expense_fn(day, rng):
            db.add(
                Expense(
                    shop_id=shop.id,
                    expense_date=day,
                    category=category,
                    amount=amount,
                    notes="Sample daily share. Edit to your real wage, rent, and meter.",
                )
            )
        db.flush()
    recompute_shop(db, shop.id)


def _last_scheduled(last_index: int, interval: int, offset: int) -> int:
    if last_index < offset:
        return -1
    return last_index - ((last_index - offset) % interval)


def _wobble(rng: random.Random, base: float) -> float:
    factor = D("1") + D(str(round(rng.uniform(-0.015, 0.015), 4)))
    return float(q2(D(str(base)) * factor))


def _split(total: int) -> tuple[int, int, int]:
    if total <= 0:
        return 0, 0, 0
    dine = int(round(total * 0.55))
    parcel = int(round(total * 0.30))
    if dine + parcel > total:
        parcel = max(0, total - dine)
    whatsapp = total - dine - parcel
    return dine, parcel, whatsapp


def _salt_demand(day, rng: random.Random) -> dict[str, tuple[int, int, int]]:
    base = {0: 28, 1: 30, 2: 32, 3: 34, 4: 48, 5: 64, 6: 54}[day.weekday()]
    total = max(16, int(round(rng.gauss(base, 2))))
    cfr = int(round(total * 0.46))
    efr = int(round(total * 0.30))
    if cfr + efr > total:
        efr = max(0, total - cfr)
    c65 = max(0, total - cfr - efr)
    return {
        "Chicken Fried Rice": _split(cfr),
        "Egg Fried Rice": _split(efr),
        "Chicken-65 Fry": _split(c65),
    }


def _salt_expenses(day, rng: random.Random):
    weekend = day.weekday() >= 5
    return [
        ("staff", 650),
        ("rent", 400),
        ("electricity", 95 if weekend else 65),
        ("misc", int(rng.randint(25, 55))),
    ]


def _coastal_demand(day, rng: random.Random) -> dict[str, tuple[int, int, int]]:
    base = 22 if day.weekday() >= 5 else 14
    total = max(8, int(round(rng.gauss(base, 1.5))))
    fish = int(round(total * 0.55))
    egg = max(0, total - fish)
    return {"Fish Fry": _split(fish), "Egg Fried Rice": _split(egg)}


def _coastal_expenses(day, rng: random.Random):
    return [
        ("staff", 500),
        ("rent", 350),
        ("electricity", 70 if day.weekday() >= 5 else 50),
        ("misc", int(rng.randint(20, 40))),
    ]
