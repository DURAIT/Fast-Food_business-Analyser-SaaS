from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.data.market import DEMAND_BENCHMARKS, MARKET_INTROS
from app.database import get_db
from app.deps import get_current_user, scoped
from app.models import Competitor, CompetitorPrice, MenuItem, User
from app.schemas import CompetitorIn, CompetitorPatch, PriceIn, PricePatch
from app.services.matching import find_menu_match

router = APIRouter(prefix="/api", tags=["market"])


def _maps_search(name: str, address: str) -> str:
    query = quote(f"{name} {address}".strip())
    return f"https://www.google.com/maps/search/?api=1&query={query}"


def _competitor_payload(row: Competitor) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "address": row.address,
        "area": row.area,
        "rating": row.rating,
        "review_count": row.review_count,
        "opening_hours": row.opening_hours,
        "focus_items": row.focus_items,
        "source": row.source,
        "notes": row.notes,
        "maps_search_url": _maps_search(row.name, row.address),
        "prices": [
            {
                "id": price.id,
                "item_name": price.item_name,
                "their_price": float(price.their_price or 0),
                "our_price": None if price.our_price is None else float(price.our_price),
                "is_sample": bool(price.is_sample),
                "notes": price.notes,
            }
            for price in row.prices
        ],
    }


@router.get("/locality")
def locality(user: User = Depends(get_current_user)):
    shop = user.shop
    return {
        "shop_name": shop.name,
        "address": shop.address,
        "locality": shop.locality,
        "city": shop.city,
        "state": shop.state,
        "pincode": shop.pincode,
        "latitude": shop.latitude,
        "longitude": shop.longitude,
        "maps_url": shop.maps_url,
        "google_rating": shop.google_rating,
        "google_review_count": shop.google_review_count,
        "opening_hours": shop.opening_hours,
        "profile_source": shop.profile_source,
        "whatsapp_number": shop.whatsapp_number,
    }


@router.get("/competitors")
def list_competitors(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Competitor).filter(Competitor.shop_id == user.shop_id).all()
    rows.sort(key=lambda row: (-(row.review_count or 0), row.name))
    return {"competitors": [_competitor_payload(row) for row in rows]}


@router.post("/competitors", status_code=201)
def create_competitor(body: CompetitorIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = Competitor(
        shop_id=user.shop_id,
        name=body.name.strip(),
        address=body.address.strip(),
        area=body.area.strip(),
        rating=body.rating,
        review_count=body.review_count,
        opening_hours=body.opening_hours.strip(),
        focus_items=body.focus_items.strip(),
        source="owner",
        notes=body.notes.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _competitor_payload(row)


@router.patch("/competitors/{competitor_id}")
def update_competitor(
    competitor_id: int,
    body: CompetitorPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = scoped(db, Competitor, user.shop_id, competitor_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        if isinstance(value, str):
            value = value.strip()
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return _competitor_payload(row)


@router.delete("/competitors/{competitor_id}")
def delete_competitor(competitor_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = scoped(db, Competitor, user.shop_id, competitor_id)
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/competitor-prices", status_code=201)
def create_price(body: PriceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    competitor = scoped(db, Competitor, user.shop_id, body.competitor_id)
    row = CompetitorPrice(
        shop_id=user.shop_id,
        competitor_id=competitor.id,
        item_name=body.item_name.strip(),
        their_price=body.their_price,
        our_price=body.our_price,
        is_sample=False,
        notes=body.notes.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "competitor_id": row.competitor_id,
        "item_name": row.item_name,
        "their_price": float(row.their_price or 0),
        "our_price": None if row.our_price is None else float(row.our_price),
        "is_sample": False,
        "notes": row.notes,
    }


@router.patch("/competitor-prices/{price_id}")
def update_price(
    price_id: int,
    body: PricePatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = scoped(db, CompetitorPrice, user.shop_id, price_id)
    data = body.model_dump(exclude_unset=True)
    if "item_name" in data and data["item_name"]:
        row.item_name = data["item_name"].strip()
    if "their_price" in data:
        row.their_price = data["their_price"]
    if "our_price" in data:
        row.our_price = data["our_price"]
    if "notes" in data:
        row.notes = (data["notes"] or "").strip()
    row.is_sample = False
    db.commit()
    return {
        "id": row.id,
        "competitor_id": row.competitor_id,
        "item_name": row.item_name,
        "their_price": float(row.their_price or 0),
        "our_price": None if row.our_price is None else float(row.our_price),
        "is_sample": bool(row.is_sample),
        "notes": row.notes,
    }


@router.delete("/competitor-prices/{price_id}")
def delete_price(price_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = scoped(db, CompetitorPrice, user.shop_id, price_id)
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/demand")
def demand(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    names = [
        row.name
        for row in db.query(MenuItem).filter(MenuItem.shop_id == user.shop_id, MenuItem.is_active.is_(True)).all()
    ]
    market_key = user.shop.market_key if user.shop.market_key in MARKET_INTROS else "generic"
    items = []
    for bench in DEMAND_BENCHMARKS:
        matched = find_menu_match(bench["item_name"], names)
        if matched:
            group = "on_menu"
        elif bench["pantry_fit"] == "full":
            group = "pantry"
        else:
            group = "needs_more"
        items.append(
            {
                **bench,
                "on_menu": matched is not None,
                "matched_menu_item": matched,
                "gap_group": group,
                "is_benchmark": True,
            }
        )
    return {
        "market_key": market_key,
        "intro": MARKET_INTROS[market_key],
        "items": items,
    }
