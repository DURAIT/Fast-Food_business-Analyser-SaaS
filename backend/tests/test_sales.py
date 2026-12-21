import csv
import io

from tests.conftest import auth, register


def test_daily_pnl_monthly_turnover_and_csv(client):
    token = register(client, "owner@shop.test", "Shop")["access_token"]
    headers = auth(token)
    chicken = client.post(
        "/api/ingredients",
        headers=headers,
        json={"name": "Chicken", "category": "Chicken", "unit": "kg"},
    ).json()
    client.post(
        "/api/purchases",
        headers=headers,
        json={
            "ingredient_id": chicken["id"],
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 100,
            "payment_mode": "upi",
            "purchased_on": "2026-12-10",
            "supplier": "Market",
        },
    )
    dish = client.post(
        "/api/menu",
        headers=headers,
        json={"name": "Chicken Fry", "category": "fry", "selling_price": 250},
    ).json()
    client.put(
        f"/api/menu/{dish['id']}/recipe",
        headers=headers,
        json={"lines": [{"ingredient_id": chicken["id"], "quantity": 1, "unit": "kg"}]},
    )
    saved = client.put(
        "/api/sales/days",
        headers=headers,
        json={
            "sale_date": "2026-12-10",
            "lines": [
                {"menu_item_id": dish["id"], "channel": "dine_in", "plates": 2},
                {"menu_item_id": dish["id"], "channel": "parcel", "plates": 1},
                {"menu_item_id": dish["id"], "channel": "whatsapp", "plates": 1},
            ],
            "expenses": [
                {"category": "staff", "amount": 100},
                {"category": "rent", "amount": 50},
                {"category": "electricity", "amount": 0},
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    pnl = saved.json()["pnl"]
    # 4 plates × ₹250 = ₹1,000 turnover. Prep ₹100 × 4 = ₹400. Opex ₹150. Net ₹450.
    assert pnl["turnover"] == 1000
    assert pnl["prep_cost"] == 400
    assert pnl["operating_expenses"] == 150
    assert pnl["raw_material_spend"] == 1000
    assert pnl["net_profit"] == 450
    assert pnl["net_margin_pct"] == 45
    assert pnl["top_dish"]["name"] == "Chicken Fry"
    # 1 kg × 4 plates leaves 6 kg of the 10 kg bill.
    stock = client.get("/api/ingredients", headers=headers).json()["ingredients"][0]["current_stock"]
    assert stock == 6

    month = client.get("/api/sales/month?year=2026&month=12&as_of=2026-12-10", headers=headers).json()
    assert month["turnover"] == 1000
    assert month["net_profit"] == 450
    assert month["days_elapsed"] == 10
    assert month["days_in_month"] == 31
    assert month["projection_turnover"] == 3100

    dashboard = client.get("/api/dashboard?as_of=2026-12-10", headers=headers).json()
    assert dashboard["kpis"]["turnover"] == 1000
    assert dashboard["kpis"]["prep_cost"] == 400
    assert dashboard["kpis"]["net_profit"] == 450
    assert dashboard["kpis"]["mtd_turnover"] == 1000
    assert dashboard["kpis"]["month_end_projection"] == 3100
    assert dashboard["kpis"]["top_dish"]["name"] == "Chicken Fry"
    assert dashboard["kpis"]["channels"] == {"dine_in": 2, "parcel": 1, "whatsapp": 1}

    exported = client.get(
        "/api/sales/export?view=summary&start=2026-12-01&end=2026-12-10",
        headers=headers,
    )
    assert exported.status_code == 200
    rows = list(csv.DictReader(io.StringIO(exported.text.lstrip("\ufeff"))))
    dec10 = next(row for row in rows if row["date"] == "2026-12-10")
    assert float(dec10["turnover"]) == 1000
    assert float(dec10["net_profit"]) == 450
    assert dec10["top_dish"] == "Chicken Fry"
