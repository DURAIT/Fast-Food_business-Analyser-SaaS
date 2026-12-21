from tests.conftest import auth, register


def _setup(client):
    token = register(client, "owner@shop.test", "Shop")["access_token"]
    headers = auth(token)
    chicken = client.post(
        "/api/ingredients",
        headers=headers,
        json={"name": "Chicken", "category": "Chicken", "unit": "kg", "reorder_level": 1},
    ).json()
    client.post(
        "/api/purchases",
        headers=headers,
        json={
            "ingredient_id": chicken["id"],
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 200,
            "payment_mode": "cash",
            "purchased_on": "2026-12-01",
        },
    )
    dish = client.post(
        "/api/menu",
        headers=headers,
        json={"name": "Chicken Fry", "category": "fry", "selling_price": 100},
    ).json()
    saved = client.put(
        f"/api/menu/{dish['id']}/recipe",
        headers=headers,
        json={"lines": [{"ingredient_id": chicken["id"], "quantity": 100, "unit": "g"}]},
    )
    assert saved.status_code == 200, saved.text
    return headers, dish, chicken


def test_prep_cost_profit_and_margin(client):
    headers, dish, _chicken = _setup(client)
    costing = client.get(f"/api/menu/{dish['id']}/costing", headers=headers).json()
    # 100 g = 0.1 kg × ₹200 = ₹20. Price ₹100. Profit ₹80. Margin 80%.
    assert costing["prep_cost"] == 20
    assert costing["profit_per_plate"] == 80
    assert costing["gross_margin_pct"] == 80
    listed = client.get("/api/menu", headers=headers).json()["items"][0]
    assert listed["prep_cost"] == 20
    assert listed["recipe"][0]["line_cost"] == 20


def test_what_if_price_hike_changes_30_day_profit(client):
    headers, dish, chicken = _setup(client)
    saved = client.put(
        "/api/sales/days",
        headers=headers,
        json={
            "sale_date": "2026-12-10",
            "lines": [{"menu_item_id": dish["id"], "channel": "parcel", "plates": 10}],
            "expenses": [],
        },
    )
    assert saved.status_code == 200, saved.text
    result = client.post(
        "/api/menu/what-if",
        headers=headers,
        json={"ingredient_costs": {str(chicken["id"]): 210}, "as_of": "2026-12-10"},
    )
    assert result.status_code == 200, result.text
    body = result.json()
    row = body["dishes"][0]
    assert row["new_prep_cost"] == 21
    assert row["prep_cost"] == 20
    assert row["plates_30d"] == 10
    # 10 plates × ₹1 extra prep cost.
    assert body["profit_delta"] == -10


def test_selling_price_change_in_what_if(client):
    headers, dish, _chicken = _setup(client)
    client.put(
        "/api/sales/days",
        headers=headers,
        json={
            "sale_date": "2026-12-10",
            "lines": [{"menu_item_id": dish["id"], "channel": "dine_in", "plates": 4}],
            "expenses": [],
        },
    )
    result = client.post(
        "/api/menu/what-if",
        headers=headers,
        json={"selling_prices": {str(dish["id"]): 120}, "as_of": "2026-12-10"},
    ).json()
    # Profit per plate goes from 80 to 100. 4 plates → +₹80.
    assert result["profit_delta"] == 80
    assert result["dishes"][0]["new_gross_margin_pct"] == 83.3
