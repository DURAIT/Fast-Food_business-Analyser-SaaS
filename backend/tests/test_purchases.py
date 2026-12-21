from tests.conftest import auth, register


def test_weighted_average_latest_cost_and_low_stock(client):
    token = register(client, "owner@shop.test", "Shop")["access_token"]
    headers = auth(token)
    ingredient = client.post(
        "/api/ingredients",
        headers=headers,
        json={"name": "Chicken", "category": "Chicken", "unit": "kg", "reorder_level": 5, "opening_stock": 0},
    ).json()
    first = client.post(
        "/api/purchases",
        headers=headers,
        json={
            "ingredient_id": ingredient["id"],
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 200,
            "payment_mode": "cash",
            "purchased_on": "2026-12-01",
            "supplier": "Market",
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["ingredient"]["avg_unit_cost"] == 200
    assert first.json()["ingredient"]["latest_unit_cost"] == 200
    assert first.json()["ingredient"]["current_stock"] == 10

    # 500 g at ₹0.30 per gram = ₹150, which is ₹300/kg.
    second = client.post(
        "/api/purchases",
        headers=headers,
        json={
            "ingredient_id": ingredient["id"],
            "quantity": 500,
            "unit": "g",
            "unit_cost": 0.3,
            "payment_mode": "upi",
            "purchased_on": "2026-12-02",
            "supplier": "Market",
        },
    )
    assert second.status_code == 201, second.text
    updated = second.json()["ingredient"]
    # (10 kg × ₹200 + ₹150) / 10.5 kg = ₹204.7619 per kg.
    assert round(updated["avg_unit_cost"], 4) == 204.7619
    assert updated["latest_unit_cost"] == 300
    assert updated["current_stock"] == 10.5
    assert updated["is_low"] is False

    client.patch(
        f"/api/ingredients/{ingredient['id']}",
        headers=headers,
        json={"reorder_level": 12},
    )
    low = client.get("/api/materials/summary?as_of=2026-12-02", headers=headers).json()
    assert low["low_stock"][0]["name"] == "Chicken"
    assert low["month_spend"] == 2150
    assert low["by_category"][0]["category"] == "Chicken"
    assert low["by_category"][0]["amount"] == 2150

    blocked = client.patch(
        f"/api/ingredients/{ingredient['id']}",
        headers=headers,
        json={"avg_unit_cost": 1},
    )
    assert blocked.status_code == 400


def test_purchase_total_uses_entered_unit(client):
    token = register(client, "owner@shop.test", "Shop")["access_token"]
    headers = auth(token)
    oil = client.post(
        "/api/ingredients",
        headers=headers,
        json={"name": "Cooking Oil", "category": "Cooking Oil", "unit": "litre"},
    ).json()
    bought = client.post(
        "/api/purchases",
        headers=headers,
        json={
            "ingredient_id": oil["id"],
            "quantity": 750,
            "unit": "ml",
            "unit_cost": 0.16,
            "payment_mode": "cash",
            "purchased_on": "2026-12-03",
        },
    ).json()["purchase"]
    assert bought["quantity"] == 0.75
    assert bought["unit"] == "litre"
    assert bought["total_cost"] == 120
    assert bought["unit_cost"] == 160
