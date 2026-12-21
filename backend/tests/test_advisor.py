from app.services.advisor import (
    Analysis,
    CompetitorSnap,
    DishSnap,
    IngredientSnap,
    RecipeBit,
    generate_recommendations,
)
from tests.conftest import auth, register


def _analysis() -> Analysis:
    return Analysis(
        shop_name="Salt & pepper fastfood",
        city="Salem",
        review_count=4,
        rating=4.5,
        opening_hours="",
        maps_url="https://maps.app.goo.gl/JUgBsvDMgRif522Y7",
        whatsapp_number="+91 9080034010",
        dishes=[
            DishSnap("Egg Fried Rice", 100, 40, 40, [RecipeBit("Eggs", 1.5, "piece")]),
            DishSnap(
                "Chicken-65 Fry",
                200,
                80,
                10,
                [RecipeBit("Chicken", 1, "kg")],
            ),
            DishSnap("Watery Soup", 100, 80, 10, []),
        ],
        competitors=[
            CompetitorSnap("Aziz Biryani & Catering", "6 AM–10 PM", 230, 4.8),
            CompetitorSnap("Thooyam", "11 AM–12 AM", 44, 4.5),
        ],
        ingredients=[
            IngredientSnap("Chicken", "kg", 200, 250, 2, 4, 10),
        ],
        turnover_30d=10000,
        net_profit_30d=2000,
        whatsapp_plates_30d=2,
        total_plates_30d=60,
    )


def test_advisor_rupee_math_and_priority_actions():
    recs = {row.code: row for row in generate_recommendations(_analysis())}
    # Combo: price 100+110=210, cost 40+40=80, profit 130 vs egg-rice profit 60.
    # Extra ₹70 × 25% of 40 plates = ₹700.
    assert recs["combo-egg-rice-half-c65"].impact_inr == 700
    assert "Half portion" in recs["combo-egg-rice-half-c65"].body
    # 5% of ₹10,000 at a 20% net margin.
    assert recs["review-gap"].impact_inr == 100
    assert "4 Google reviews" in recs["review-gap"].body
    # Latest ₹250 vs average ₹200 on 10 kg used with the chicken plates (recipe 1 kg × 10).
    assert recs["cost-spike-chicken"].impact_inr == 500
    assert recs["thin-margin-watery-soup"].impact_inr == 300
    assert recs["gap-pepper-chicken"].impact_inr > 0
    assert recs["hours-late-service"].code == "hours-late-service"
    assert "wa.me" not in recs["whatsapp-orders"].body or "WhatsApp" in recs["whatsapp-orders"].title
    assert recs["low-stock"].code == "low-stock"


def test_recommendation_status_is_kept_on_refresh(client):
    token = register(client, "owner@shop.test", "Shop", city="Salem")["access_token"]
    headers = auth(token)
    first = client.get("/api/advisor/recommendations?as_of=2026-12-10", headers=headers)
    assert first.status_code == 200, first.text
    rows = first.json()["recommendations"]
    review = next(row for row in rows if row["code"] == "review-gap")
    updated = client.patch(
        f"/api/advisor/recommendations/{review['id']}",
        headers=headers,
        json={"status": "in_progress"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"
    second = client.get("/api/advisor/recommendations?as_of=2026-12-10", headers=headers).json()
    again = next(row for row in second["recommendations"] if row["code"] == "review-gap")
    assert again["status"] == "in_progress"
    assert again["id"] == review["id"]


def test_growth_kit_uses_the_shop_number(client):
    token = register(
        client,
        "owner@shop.test",
        "Salt & pepper fastfood",
        whatsapp_number="+91 9080034010",
        city="Salem",
    )["access_token"]
    kit = client.get("/api/growth/kit", headers=auth(token)).json()
    assert kit["order_link"].startswith("https://wa.me/919080034010?text=")
    assert "Salt & pepper fastfood" in kit["broadcast_text"]
