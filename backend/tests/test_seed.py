from sqlalchemy import func

from app.models import Ingredient, Purchase, RecipeLine, SaleLine, Shop, User
from app.services.units import D, to_base
from tests.conftest import auth


def test_flagship_seed_books_competitors_and_isolation(client):
    from app.database import SessionLocal
    from app.seed import seed_database

    assert SessionLocal is not None
    db = SessionLocal()
    try:
        seed_database(db)
        seed_database(db)  # second run must not duplicate the shop
        shops = db.query(Shop).all()
        assert len(shops) == 2
    finally:
        db.close()

    login = client.post(
        "/api/auth/login",
        json={"email": "owner@saltandpepper.example", "password": "SaltPepper123"},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    token = body["access_token"]
    headers = auth(token)
    shop = body["user"]["shop"]
    assert shop["name"] == "Salt & pepper fastfood"
    assert shop["latitude"] == 11.6554965
    assert shop["longitude"] == 78.1585614
    assert shop["maps_url"] == "https://maps.app.goo.gl/JUgBsvDMgRif522Y7"
    assert shop["google_rating"] == 4.5
    assert shop["google_review_count"] == 4
    assert shop["whatsapp_number"] == "+91 9080034010"
    assert shop["books_are_sample"] is True
    assert shop["profile_source"] == "google_maps"
    assert "I Agraharam" in shop["address"]

    menu = client.get("/api/menu", headers=headers).json()["items"]
    by_name = {item["name"]: item for item in menu}
    assert set(by_name) == {"Chicken Fried Rice", "Egg Fried Rice", "Chicken-65 Fry"}
    rice = by_name["Chicken Fried Rice"]
    assert rice["is_sample_price"] is True
    assert 25 <= rice["prep_cost"] <= 70
    assert rice["selling_price"] == 140
    assert rice["profit_per_plate"] == round(rice["selling_price"] - rice["prep_cost"], 2)
    assert rice["gross_margin_pct"] > 50

    rivals = client.get("/api/competitors", headers=headers).json()["competitors"]
    assert {row["name"] for row in rivals} == {
        "Aziz Biryani & Catering",
        "A.M Biriyani and Fast Food",
        "AlMinar Biriyani",
        "Thooyam - Biryani, Air Fried Chicken & Fast Food",
        "RK BIRYANI FAST FOOD",
        "Mr Food",
    }
    by_rival = {row["name"]: row for row in rivals}
    assert by_rival["Aziz Biryani & Catering"]["rating"] == 4.8
    assert by_rival["Aziz Biryani & Catering"]["review_count"] == 230
    assert by_rival["Aziz Biryani & Catering"]["opening_hours"] == "6 AM–10 PM"
    assert by_rival["A.M Biriyani and Fast Food"]["rating"] == 3.2
    assert by_rival["A.M Biriyani and Fast Food"]["review_count"] == 779
    assert by_rival["AlMinar Biriyani"]["review_count"] == 242
    assert by_rival["Thooyam - Biryani, Air Fried Chicken & Fast Food"]["opening_hours"] == "11 AM–12 AM"
    assert by_rival["RK BIRYANI FAST FOOD"]["review_count"] == 19
    assert by_rival["Mr Food"]["rating"] == 5.0
    assert by_rival["Mr Food"]["review_count"] == 187
    assert all(price["is_sample"] for row in rivals for price in row["prices"])

    dashboard = client.get("/api/dashboard", headers=headers).json()
    assert dashboard["kpis"]["turnover"] > 0
    assert dashboard["notice"]
    assert "sample" in dashboard["notice"].lower()
    assert len(dashboard["series"]) == 30
    assert dashboard["whatsapp"]["url"].startswith("https://wa.me/919080034010?text=")
    assert dashboard["low_stock"]

    demand = client.get("/api/demand", headers=headers).json()
    gaps = {row["item_name"]: row for row in demand["items"]}
    assert gaps["Chicken Fried Rice"]["on_menu"] is True
    assert gaps["Chicken 65"]["on_menu"] is True
    assert gaps["Pepper Chicken"]["on_menu"] is False
    assert gaps["Pepper Chicken"]["gap_group"] == "pantry"
    assert gaps["Chicken Biryani"]["on_menu"] is False

    recs = {row["code"] for row in client.get("/api/advisor/recommendations", headers=headers).json()["recommendations"]}
    assert "combo-egg-rice-half-c65" in recs
    assert "review-gap" in recs
    assert "gap-pepper-chicken" in recs
    assert "gap-schezwan-fried-rice" in recs
    assert "cost-spike-chicken" in recs

    other = client.post(
        "/api/auth/login",
        json={"email": "owner@coastalbites.example", "password": "CoastalBites123"},
    )
    assert other.status_code == 200, other.text
    other_headers = auth(other.json()["access_token"])
    other_rivals = client.get("/api/competitors", headers=other_headers).json()["competitors"]
    assert [row["name"] for row in other_rivals] == ["Besant Nagar Snacks Corner"]
    assert "Aziz" not in other_rivals[0]["name"]
    assert other.json()["user"]["shop"]["profile_source"] == "sample"

    db = SessionLocal()
    try:
        flagship = db.query(User).filter(User.email == "owner@saltandpepper.example").one().shop_id
        _assert_stock_identity(db, flagship)
        sale_days = db.query(func.count(func.distinct(SaleLine.sale_date))).filter(SaleLine.shop_id == flagship).scalar()
        assert sale_days == 30
    finally:
        db.close()


def _assert_stock_identity(db, shop_id: int) -> None:
    ingredients = db.query(Ingredient).filter(Ingredient.shop_id == shop_id).all()
    for ingredient in ingredients:
        purchased = (
            db.query(func.coalesce(func.sum(Purchase.quantity), 0))
            .filter(Purchase.shop_id == shop_id, Purchase.ingredient_id == ingredient.id)
            .scalar()
        )
        consumed = D(0)
        rows = (
            db.query(SaleLine, RecipeLine)
            .join(RecipeLine, RecipeLine.menu_item_id == SaleLine.menu_item_id)
            .filter(
                SaleLine.shop_id == shop_id,
                RecipeLine.shop_id == shop_id,
                RecipeLine.ingredient_id == ingredient.id,
            )
            .all()
        )
        for sale, recipe in rows:
            consumed += D(sale.plates) * to_base(recipe.quantity, recipe.unit, ingredient.unit)
        expected = D(ingredient.opening_stock) + D(purchased) - consumed
        assert abs(expected - D(ingredient.current_stock)) < D("0.02"), ingredient.name
