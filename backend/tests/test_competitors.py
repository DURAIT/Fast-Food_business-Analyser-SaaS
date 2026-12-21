from tests.conftest import auth, register


def test_competitor_and_price_crud(client):
    token = register(client, "owner@shop.test", "Salt Shop", city="Salem")["access_token"]
    headers = auth(token)
    created = client.post(
        "/api/competitors",
        headers=headers,
        json={
            "name": "Evening Stall",
            "address": "Cherry Road, Salem",
            "area": "Cherry Road",
            "rating": 4.2,
            "review_count": 15,
            "opening_hours": "11 AM–11 PM",
            "focus_items": "Fried rice",
        },
    )
    assert created.status_code == 201, created.text
    rival = created.json()
    assert rival["source"] == "owner"
    patched = client.patch(
        f"/api/competitors/{rival['id']}",
        headers=headers,
        json={"review_count": 18, "opening_hours": "11 AM–12 AM"},
    ).json()
    assert patched["review_count"] == 18

    price = client.post(
        "/api/competitor-prices",
        headers=headers,
        json={
            "competitor_id": rival["id"],
            "item_name": "Chicken Fried Rice",
            "their_price": 150,
            "our_price": 140,
            "notes": "Seen on a parcel bill",
        },
    )
    assert price.status_code == 201, price.text
    assert price.json()["is_sample"] is False
    edited = client.patch(
        f"/api/competitor-prices/{price.json()['id']}",
        headers=headers,
        json={"their_price": 155},
    ).json()
    assert edited["their_price"] == 155

    listed = client.get("/api/competitors", headers=headers).json()["competitors"]
    assert listed[0]["name"] == "Evening Stall"
    assert listed[0]["prices"][0]["their_price"] == 155

    demand = client.get("/api/demand", headers=headers).json()
    assert demand["market_key"] == "salem"
    assert "benchmark" in demand["intro"].lower() or "estimate" in demand["intro"].lower()
    names = {item["item_name"] for item in demand["items"]}
    assert "Chicken Biryani" in names
    assert "Pepper Chicken" in names
    assert all(item["is_benchmark"] for item in demand["items"])

    assert client.delete(f"/api/competitor-prices/{price.json()['id']}", headers=headers).status_code == 200
    assert client.delete(f"/api/competitors/{rival['id']}", headers=headers).status_code == 200
    assert client.get("/api/competitors", headers=headers).json()["competitors"] == []


def test_other_shop_cannot_edit_competitor_price(client):
    token_a = register(client, "a@shops.test", "A")["access_token"]
    token_b = register(client, "b@shops.test", "B")["access_token"]
    rival = client.post("/api/competitors", headers=auth(token_a), json={"name": "Rival"}).json()
    missing = client.patch(f"/api/competitors/{rival['id']}", headers=auth(token_b), json={"name": "Hijack"})
    assert missing.status_code == 404
    assert client.get("/api/competitors", headers=auth(token_a)).json()["competitors"][0]["name"] == "Rival"
