from datetime import date

from sqlalchemy.orm import Session

from app.models import Recommendation, Shop
from app.services.advisor import generate_recommendations
from app.services.analysis import load_analysis
from app.services.openai_tips import openai_tips


def sync_recommendations(db: Session, shop: Shop, as_of: date) -> list[Recommendation]:
    analysis = load_analysis(db, shop, as_of)
    drafts = generate_recommendations(analysis)
    drafts.extend(openai_tips(analysis))
    existing = {
        row.code: row
        for row in db.query(Recommendation).filter(Recommendation.shop_id == shop.id).all()
    }
    seen: set[str] = set()
    for draft in drafts:
        seen.add(draft.code)
        row = existing.get(draft.code)
        if row is None:
            row = Recommendation(shop_id=shop.id, code=draft.code, status="todo", source=draft.source)
            db.add(row)
        row.title = draft.title
        row.category = draft.category
        row.body = draft.body
        row.impact_inr = draft.impact_inr
        row.impact_label = draft.impact_label
        row.priority = draft.priority
        row.source = draft.source
    for code, row in existing.items():
        if code not in seen and row.status == "todo":
            db.delete(row)
    db.flush()
    rows = db.query(Recommendation).filter(Recommendation.shop_id == shop.id).all()
    rows.sort(key=lambda row: (row.priority, -(float(row.impact_inr or 0))))
    return rows


def recommendation_payload(row: Recommendation) -> dict:
    return {
        "id": row.id,
        "code": row.code,
        "title": row.title,
        "category": row.category,
        "body": row.body,
        "impact_inr": float(row.impact_inr or 0),
        "impact_label": row.impact_label,
        "priority": row.priority,
        "status": row.status,
        "source": row.source,
    }
