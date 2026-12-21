from urllib.parse import quote

from app.models import Shop
from app.services.units import f2


def wa_digits(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 10:
        return "91" + digits
    return digits


def wa_link(phone: str, text: str) -> str:
    digits = wa_digits(phone)
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(text)}"


def inr_words(value: float) -> str:
    amount = f2(value)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    whole, _, frac = f"{absolute:.2f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = [tail]
        while head:
            groups.append(head[-2:])
            head = head[:-2]
        whole_fmt = ",".join(reversed(groups))
    else:
        whole_fmt = whole or "0"
    if frac == "00":
        return f"₹{sign}{whole_fmt}"
    return f"₹{sign}{whole_fmt}.{frac}"


def daily_summary_text(shop: Shop, pnl: dict, low_stock: list[dict]) -> str:
    top = pnl.get("top_dish")
    top_line = (
        f"Top dish: {top['name']} ({top['plates']} plates, {inr_words(top['turnover'])})"
        if top
        else "Top dish: no plates entered yet"
    )
    if low_stock:
        low_lines = "\n".join(
            f"- {row['name']}: {row['current_stock']} {row['unit']} (reorder {row['reorder_level']})"
            for row in low_stock
        )
    else:
        low_lines = "- None"
    return (
        f"{shop.name} — daily books ({pnl['date']})\n"
        f"\n"
        f"Turnover: {inr_words(pnl['turnover'])}\n"
        f"Raw material spend: {inr_words(pnl['raw_material_spend'])}\n"
        f"Food prep cost: {inr_words(pnl['prep_cost'])}\n"
        f"Operating expenses: {inr_words(pnl['operating_expenses'])}\n"
        f"Net profit: {inr_words(pnl['net_profit'])} ({pnl['net_margin_pct']}%)\n"
        f"\n"
        f"{top_line}\n"
        f"\n"
        f"Low stock:\n"
        f"{low_lines}\n"
        f"\n"
        f"Net profit = turnover − prep cost of plates sold − staff, rent share, electricity, and misc. "
        f"Raw-material purchases are stock, not subtracted again."
    )


def growth_kit(shop: Shop, menu: list[dict]) -> dict:
    order_text = (
        f"Hi {shop.name}, I would like to order.\n"
        f"Name:\n"
        f"Parcel or dine-in:\n"
        f"Items:"
    )
    lines = []
    for item in menu:
        price = inr_words(item["selling_price"])
        sample = " (sample price)" if item.get("is_sample_price") else ""
        lines.append(f"• {item['name']} — {price}{sample}")
    menu_block = "\n".join(lines) if lines else "• Menu coming up — ask what is on the wok today"
    broadcast = (
        f"{shop.name}\n"
        f"{shop.locality + ', ' if shop.locality else ''}{shop.city}\n"
        f"\n"
        f"Today's menu:\n"
        f"{menu_block}\n"
        f"\n"
        f"Reply to this chat to order. Dine-in, parcel, and WhatsApp — say which one.\n"
        f"Google listing: {shop.maps_url or 'add your Maps link in shop settings'}"
    )
    review = (
        f"Thanks for eating at {shop.name}. "
        f"If the plate was good, a Google review helps this small shop more than anything else"
        + (f": {shop.maps_url}" if shop.maps_url else ".")
        + " It takes half a minute. Thank you."
    )
    return {
        "whatsapp_number": shop.whatsapp_number,
        "order_link": wa_link(shop.whatsapp_number, order_text),
        "order_text": order_text,
        "broadcast_text": broadcast,
        "review_text": review,
        "maps_url": shop.maps_url,
        "review_count": shop.google_review_count,
        "rating": shop.google_rating,
    }
