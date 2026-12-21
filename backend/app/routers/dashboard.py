from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, scoped
from app.models import MenuItem, Recommendation, User
from app.schemas import StatusPatch
from app.services.clock import today_ist
from app.services.inventory import ingredient_payload, low_stock
from app.services.menu_board import menu_payload
from app.services.metrics import channel_plates, day_pnl, dish_totals, month_ledger, series, top_dish
from app.services.recommendations import recommendation_payload, sync_recommendations
from app.services.shop_view import sample_notice, shop_payload
from app.services.whatsapp import daily_summary_text, growth_kit, wa_link

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(
    as_of: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    day = as_of or today_ist()
    today = day_pnl(db, user.shop_id, day)
    yesterday = day_pnl(db, user.shop_id, day - timedelta(days=1))
    month = month_ledger(db, user.shop_id, day.year, day.month, as_of=day)
    points = series(db, user.shop_id, day, 30)
    dishes = dish_totals(db, user.shop_id, day - timedelta(days=29), day)
    dishes_today = dish_totals(db, user.shop_id, day, day)
    lows = [ingredient_payload(row) for row in low_stock(db, user.shop_id)]
    text = daily_summary_text(user.shop, today, lows)
    return {
        "as_of": day.isoformat(),
        "shop": shop_payload(user.shop),
        "notice": sample_notice(user.shop),
        "kpis": {
            "turnover": today["turnover"],
            "raw_material_spend": today["raw_material_spend"],
            "prep_cost": today["prep_cost"],
            "operating_expenses": today["operating_expenses"],
            "net_profit": today["net_profit"],
            "net_margin_pct": today["net_margin_pct"],
            "yesterday_turnover": yesterday["turnover"],
            "yesterday_net_profit": yesterday["net_profit"],
            "mtd_turnover": month["turnover"],
            "mtd_net_profit": month["net_profit"],
            "month_end_projection": month["projection_turnover"],
            "month_end_net_projection": month["projection_net_profit"],
            "days_elapsed": month["days_elapsed"],
            "days_in_month": month["days_in_month"],
            "month_label": month["label"],
            "top_dish": top_dish(dishes_today),
            "channels": channel_plates(db, user.shop_id, day),
            "plates": today["plates"],
        },
        "series": [
            {
                "date": point["date"],
                "turnover": point["turnover"],
                "prep_cost": point["prep_cost"],
                "net_profit": point["net_profit"],
            }
            for point in points
        ],
        "monthly": _recent_months(db, user.shop_id, day),
        "dishes": dishes,
        "low_stock": lows,
        "whatsapp": {"url": wa_link(user.shop.whatsapp_number, text), "text": text},
    }


def _recent_months(db: Session, shop_id: int, as_of: date) -> list[dict]:
    year, month = as_of.year, as_of.month
    pairs: list[tuple[int, int]] = []
    for _ in range(6):
        pairs.append((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months = []
    for year, month in reversed(pairs):
        ledger = month_ledger(db, shop_id, year, month, as_of=as_of)
        current = year == as_of.year and month == as_of.month
        if ledger["turnover"] == 0 and ledger["prep_cost"] == 0 and not current:
            continue
        months.append(
            {
                "label": ledger["label"],
                "year": year,
                "month": month,
                "turnover": ledger["turnover"],
                "net_profit": ledger["net_profit"],
                "prep_cost": ledger["prep_cost"],
            }
        )
    return months


@router.get("/advisor/recommendations")
def recommendations(
    as_of: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = sync_recommendations(db, user.shop, as_of or today_ist())
    db.commit()
    return {"recommendations": [recommendation_payload(row) for row in rows]}


@router.post("/advisor/refresh")
def refresh(
    as_of: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = sync_recommendations(db, user.shop, as_of or today_ist())
    db.commit()
    return {"recommendations": [recommendation_payload(row) for row in rows]}


@router.patch("/advisor/recommendations/{recommendation_id}")
def set_status(
    recommendation_id: int,
    body: StatusPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = scoped(db, Recommendation, user.shop_id, recommendation_id)
    row.status = body.status
    db.commit()
    db.refresh(row)
    return recommendation_payload(row)


@router.get("/growth/kit")
def kit(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = (
        db.query(MenuItem)
        .filter(MenuItem.shop_id == user.shop_id, MenuItem.is_active.is_(True))
        .order_by(MenuItem.name)
        .all()
    )
    menu = [menu_payload(db, user.shop_id, item) for item in items]
    payload = growth_kit(user.shop, menu)
    rival = []
    from app.models import Competitor

    for row in db.query(Competitor).filter(Competitor.shop_id == user.shop_id).all():
        if row.review_count:
            rival.append(row.review_count)
    payload["competitor_review_counts"] = sorted(rival, reverse=True)
    payload["notice"] = sample_notice(user.shop)
    return payload
