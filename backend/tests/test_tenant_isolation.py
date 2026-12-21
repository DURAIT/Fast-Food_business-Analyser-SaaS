from tests.conftest import auth, register


def _token(client, email, shop):
    return register(client, email, shop)["access_token"]


def test_shop_b_cannot_read_or_change_shop_a(client):
    token_a = _token(client, "a@shops.test", "Shop A")
    token_b = _token(client, "b@shops.test", "Shop B")
    headers_a = auth(token_a)
    headers_b = auth(token_b)

    ingredient = client.post(
        "/api/ingredients",
        headers=headers_a,
        json={"name": "Chicken", "category": "Chicken", "unit": "kg", "reorder_level": 1, "avg_unit_cost": 100},
    )
    assert ingredient.status_code == 201, ingredient.text
    ingredient_id = ingredient.json()["id"]

    assert client.get("/api/ingredients", headers=headers_b).json()["ingredients"] == []
    assert client.patch(f"/api/ingredients/{ingredient_id}", headers=headers_b, json={"reorder_level": 9}).status_code == 404
    still = client.get("/api/ingredients", headers=headers_a).json()["ingredients"][0]
    assert still["reorder_level"] == 1

    purchase = client.post(
        "/api/purchases",
        headers=headers_a,
        json={
            "ingredient_id": ingredient_id,
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 100,
            "payment_mode": "cash",
            "purchased_on": "2026-12-01",
            "supplier": "A's market",
        },
    )
    assert purchase.status_code == 201, purchase.text
    purchase_id = purchase.json()["purchase"]["id"]
    assert client.get("/api/purchases", headers=headers_b).json()["purchases"] == []
    assert client.delete(f"/api/purchases/{purchase_id}", headers=headers_b).status_code == 404
    assert len(client.get("/api/purchases", headers=headers_a).json()["purchases"]) == 1

    # Shop B buys the same ingredient name at a different price. A's average stays ₹100.
    b_ingredient = client.post(
        "/api/ingredients",
        headers=headers_b,
        json={"name": "Chicken", "category": "Chicken", "unit": "kg"},
    ).json()
    client.post(
        "/api/purchases",
        headers=headers_b,
        json={
            "ingredient_id": b_ingredient["id"],
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 500,
            "payment_mode": "upi",
            "purchased_on": "2026-12-01",
        },
    )
    a_cost = client.get("/api/ingredients", headers=headers_a).json()["ingredients"][0]["avg_unit_cost"]
    b_cost = client.get("/api/ingredients", headers=headers_b).json()["ingredients"][0]["avg_unit_cost"]
    assert a_cost == 100
    assert b_cost == 500

    dish = client.post(
        "/api/menu",
        headers=headers_a,
        json={"name": "Chicken Fry", "selling_price": 150, "category": "fry"},
    ).json()
    recipe = client.put(
        f"/api/menu/{dish['id']}/recipe",
        headers=headers_a,
        json={"lines": [{"ingredient_id": ingredient_id, "quantity": 100, "unit": "g"}]},
    )
    assert recipe.status_code == 200, recipe.text
    assert client.get("/api/menu", headers=headers_b).json()["items"] == []
    assert client.patch(f"/api/menu/{dish['id']}", headers=headers_b, json={"selling_price": 1}).status_code == 404
    assert client.get("/api/menu", headers=headers_a).json()["items"][0]["selling_price"] == 150

    saved = client.put(
        "/api/sales/days",
        headers=headers_a,
        json={
            "sale_date": "2026-12-10",
            "lines": [{"menu_item_id": dish["id"], "channel": "dine_in", "plates": 4}],
            "expenses": [{"category": "staff", "amount": 100}],
        },
    )
    assert saved.status_code == 200, saved.text
    b_day = client.get("/api/sales/days?sale_date=2026-12-10", headers=headers_b).json()
    assert b_day["lines"] == []
    assert b_day["pnl"]["turnover"] == 0
    a_dash = client.get("/api/dashboard?as_of=2026-12-10", headers=headers_a).json()
    b_dash = client.get("/api/dashboard?as_of=2026-12-10", headers=headers_b).json()
    assert a_dash["kpis"]["turnover"] == 600
    assert b_dash["kpis"]["turnover"] == 0

    rival = client.post(
        "/api/competitors",
        headers=headers_a,
        json={"name": "Secret Rival", "review_count": 10, "rating": 4},
    ).json()
    assert client.get("/api/competitors", headers=headers_b).json()["competitors"] == []
    assert client.delete(f"/api/competitors/{rival['id']}", headers=headers_b).status_code == 404
    assert client.get("/api/competitors", headers=headers_a).json()["competitors"][0]["name"] == "Secret Rival"

    recs = client.get("/api/advisor/recommendations?as_of=2026-12-10", headers=headers_a).json()["recommendations"]
    assert recs
    assert client.patch(
        f"/api/advisor/recommendations/{recs[0]['id']}",
        headers=headers_b,
        json={"status": "done"},
    ).status_code == 404
    again = client.get("/api/advisor/recommendations?as_of=2026-12-10", headers=headers_a).json()["recommendations"]
    assert again[0]["status"] == recs[0]["status"]
