"""Optional narrative tips. The rule engine does not depend on this."""

import json
import logging

import httpx

from app.config import get_settings
from app.services.advisor import Analysis, Draft
from app.services.units import f2

logger = logging.getLogger("spicebooks.openai")


def openai_tips(analysis: Analysis) -> list[Draft]:
    settings = get_settings()
    key = (settings.openai_api_key or "").strip()
    if not key:
        return []
    dishes = [
        {
            "name": dish.name,
            "price": dish.selling_price,
            "prep_cost": dish.prep_cost,
            "plates_30d": dish.plates_30d,
        }
        for dish in analysis.dishes
    ]
    payload = {
        "city": analysis.city,
        "turnover_30d": analysis.turnover_30d,
        "net_profit_30d": analysis.net_profit_30d,
        "review_count": analysis.review_count,
        "rating": analysis.rating,
        "dishes": dishes,
        "competitor_review_counts": [c.review_count for c in analysis.competitors],
    }
    prompt = (
        "You advise a small Indian fast-food shop owner. Reply with JSON only: "
        "an array of up to 3 objects with keys title, body, impact_inr. "
        "impact_inr is a rough 30-day rupee estimate and may be 0. "
        "Be concrete, short, and do not invent ratings or addresses. "
        "Do not tell them to buy software. Data:\n"
        + json.dumps(payload)
    )
    try:
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": settings.openai_model,
                "temperature": 0.3,
                "messages": [
                    {"role": "system", "content": "You output JSON arrays only."},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=8.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return _parse(content)
    except Exception:
        logger.warning("Optional OpenAI tips skipped", exc_info=True)
        return []


def _parse(content: str) -> list[Draft]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("recommendations") or data.get("tips") or []
    drafts = []
    for index, item in enumerate(data[:3], start=1):
        title = str(item.get("title") or "").strip()[:180]
        body = str(item.get("body") or "").strip()[:1200]
        if not title or not body:
            continue
        drafts.append(
            Draft(
                code=f"openai-{index}",
                title=title,
                category="advisor",
                body=body + " (Optional model note — check it against your own bills.)",
                impact_inr=float(f2(item.get("impact_inr") or 0)),
                impact_label="model estimate",
                priority=40 + index,
                source="openai",
            )
        )
    return drafts
