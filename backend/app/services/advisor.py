"""Rule-based advisor.

Every recommendation is computed from the shop's own books, menu, and the
competitor rows that shop saved. Estimated rupee impact is a 30-day run-rate
with the assumption written in the body. Nothing here calls a network.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.services.matching import find_menu_match, matches_benchmark
from app.services.units import D, f2, q2


@dataclass
class RecipeBit:
    ingredient: str
    base_quantity: float
    unit: str


@dataclass
class DishSnap:
    name: str
    selling_price: float
    prep_cost: float
    plates_30d: int
    recipe: list[RecipeBit] = field(default_factory=list)

    @property
    def profit(self) -> float:
        return f2(D(self.selling_price) - D(self.prep_cost))


@dataclass
class CompetitorSnap:
    name: str
    opening_hours: str
    review_count: int | None
    rating: float | None


@dataclass
class IngredientSnap:
    name: str
    unit: str
    avg_unit_cost: float
    latest_unit_cost: float
    current_stock: float
    reorder_level: float
    used_base_qty_30d: float


@dataclass
class Analysis:
    shop_name: str
    city: str
    review_count: int | None
    rating: float | None
    opening_hours: str
    maps_url: str
    whatsapp_number: str
    dishes: list[DishSnap]
    competitors: list[CompetitorSnap]
    ingredients: list[IngredientSnap]
    turnover_30d: float
    net_profit_30d: float
    whatsapp_plates_30d: int
    total_plates_30d: int


@dataclass
class Draft:
    code: str
    title: str
    category: str
    body: str
    impact_inr: float
    impact_label: str
    priority: int
    source: str = "rules"


def generate_recommendations(analysis: Analysis) -> list[Draft]:
    drafts: list[Draft] = []
    drafts.extend(_cost_spikes(analysis))
    drafts.extend(_thin_margins(analysis))
    review = _review_gap(analysis)
    if review:
        drafts.append(review)
    drafts.extend(_menu_gaps(analysis))
    combo = _combo(analysis)
    if combo:
        drafts.append(combo)
    hours = _hours(analysis)
    if hours:
        drafts.append(hours)
    whatsapp = _whatsapp(analysis)
    if whatsapp:
        drafts.append(whatsapp)
    stock = _low_stock(analysis)
    if stock:
        drafts.append(stock)
    net = _net_margin(analysis)
    if net:
        drafts.append(net)
    drafts.sort(key=lambda item: (item.priority, -item.impact_inr))
    return drafts


def _find(analysis: Analysis, *needles: str) -> DishSnap | None:
    for dish in analysis.dishes:
        if any(matches_benchmark(needle, dish.name) or needle.lower() in dish.name.lower() for needle in needles):
            return dish
    # direct name contains
    for dish in analysis.dishes:
        folded = dish.name.lower()
        if any(needle.lower() in folded for needle in needles):
            return dish
    return None


def _cost_spikes(analysis: Analysis) -> list[Draft]:
    drafts = []
    usage = {bit.ingredient: 0.0 for bit in _all_bits(analysis)}
    for dish in analysis.dishes:
        for bit in dish.recipe:
            usage[bit.ingredient] = usage.get(bit.ingredient, 0) + bit.base_quantity * dish.plates_30d
    for ingredient in analysis.ingredients:
        avg = D(ingredient.avg_unit_cost)
        latest = D(ingredient.latest_unit_cost)
        if avg <= 0 or latest <= avg * D("1.08"):
            continue
        if ingredient.name.lower() not in {"chicken", "cooking oil", "eggs", "rice"} and latest - avg < D("1"):
            continue
        used = D(usage.get(ingredient.name, ingredient.used_base_qty_30d))
        extra = q2((latest - avg) * used) if used > 0 else q2(0)
        gap_pct = f2((latest - avg) / avg * D(100))
        touch = []
        for dish in analysis.dishes:
            for bit in dish.recipe:
                if bit.ingredient == ingredient.name and bit.base_quantity > 0:
                    delta = f2((latest - avg) * D(bit.base_quantity))
                    touch.append(f"{dish.name} uses { _fmt_qty(bit.base_quantity, bit.unit) } → about ₹{delta} more prep per plate")
        touch_text = "; ".join(touch[:3]) if touch else "Check the plates that use it."
        drafts.append(
            Draft(
                code=f"cost-spike-{_slug(ingredient.name)}",
                title=f"{ingredient.name} just got more expensive",
                category="food_cost",
                priority=1,
                impact_inr=float(extra),
                impact_label="profit exposed over 30 days",
                body=(
                    f"Latest {ingredient.name.lower()} bill is ₹{_inr(latest)}/{ingredient.unit} against your average of "
                    f"₹{_inr(avg)}/{ingredient.unit} ({gap_pct}% higher). {touch_text}. "
                    f"If this price holds and you sell a similar 30 days without changing the portion or the board price, "
                    f"about ₹{_inr(extra)} of profit is exposed. Weigh the chicken (or the oil) for one service, "
                    f"push the egg plate, or lift the chicken plates by a few rupees until the market cools. "
                    f"This is your purchase ledger, not a commodity forecast."
                ),
            )
        )
    return drafts


def _thin_margins(analysis: Analysis) -> list[Draft]:
    drafts = []
    for dish in analysis.dishes:
        if dish.selling_price <= 0:
            continue
        margin = (D(dish.selling_price) - D(dish.prep_cost)) / D(dish.selling_price) * D(100)
        if margin >= 50:
            continue
        monthly = q2(D(dish.plates_30d) * (D(dish.selling_price) * D("0.5") - D(dish.profit)))
        # Rupees of gross profit missing versus a 50% food margin, over the last 30 days of plates.
        target_profit = q2(D(dish.selling_price) * D("0.5"))
        gap_per_plate = q2(target_profit - D(dish.profit))
        if gap_per_plate < 0:
            gap_per_plate = q2(0)
        impact = q2(D(dish.plates_30d) * gap_per_plate)
        drafts.append(
            Draft(
                code=f"thin-margin-{_slug(dish.name)}",
                title=f"{dish.name} is under a 50% food margin",
                category="food_cost",
                priority=2,
                impact_inr=float(impact),
                impact_label="to reach a 50% food margin",
                body=(
                    f"{dish.name} sells at ₹{_inr(dish.selling_price)} and costs about ₹{_inr(dish.prep_cost)} to prep "
                    f"({f2(margin)}% food margin, ₹{_inr(dish.profit)} profit per plate). "
                    f"A 50% food margin on this price would keep ₹{_inr(target_profit)} per plate. "
                    f"Across {dish.plates_30d} plates in the last 30 days, closing that gap is about ₹{_inr(impact)}. "
                    f"Look at the heaviest line in the recipe before you discount the dish."
                ),
            )
        )
        _ = monthly
    return drafts


def _review_gap(analysis: Analysis) -> Draft | None:
    reviews = analysis.review_count if analysis.review_count is not None else 0
    rival_reviews = [c.review_count or 0 for c in analysis.competitors]
    if not rival_reviews and reviews >= 50:
        return None
    busiest = max(rival_reviews) if rival_reviews else 0
    if reviews >= 50 and reviews >= busiest:
        return None
    names = ", ".join(
        f"{c.name} ({c.review_count})"
        for c in sorted(analysis.competitors, key=lambda c: c.review_count or 0, reverse=True)[:3]
        if c.review_count
    )
    margin = _net_margin_ratio(analysis)
    lift = q2(D(analysis.turnover_30d) * D("0.05") * margin) if analysis.turnover_30d else q2(0)
    rating = f"{analysis.rating:.1f}★" if analysis.rating is not None else "your rating"
    return Draft(
        code="review-gap",
        title="Ask for a Google review after every parcel",
        category="reviews",
        priority=3,
        impact_inr=float(lift),
        impact_label="if reviews lift turnover 5%",
        body=(
            f"{analysis.shop_name} is at {rating} with {reviews} Google review"
            f"{'' if reviews == 1 else 's'}. "
            + (f"Nearby: {names}. " if names else "")
            + "The rating is not the problem — people who find you cannot see a crowd of reviews yet. "
            f"Send the short review note from the WhatsApp growth kit after each parcel and WhatsApp order"
            + (f" ({analysis.maps_url}). " if analysis.maps_url else ". ")
            + f"Assumption, not a promise: a 5% turnover lift on the last 30 days (₹{_inr(analysis.turnover_30d)}) "
            f"at your net margin is about ₹{_inr(lift)}. The message is free either way."
        ),
    )


def _menu_gaps(analysis: Analysis) -> list[Draft]:
    names = [dish.name for dish in analysis.dishes]
    drafts = []
    pepper = find_menu_match("Pepper Chicken", names)
    if pepper is None and _has_ingredient(analysis, "Chicken"):
        impact = _gap_impact(analysis, anchor="Chicken-65 Fry", price_lift=20, extra_cost=3, share=0.18)
        drafts.append(
            Draft(
                code="gap-pepper-chicken",
                title="Put Pepper Chicken on the board — it matches the shop name",
                category="menu_gap",
                priority=4,
                impact_inr=impact,
                impact_label="30-day estimate",
                body=(
                    "Pepper Chicken is a regular Salem order and you already buy chicken, pepper-heavy masala, "
                    "and ginger-garlic. No new protein. Price it near Chicken-65 and tell regulars it is the "
                    f"house plate. Estimate: if 18% of recent chicken-fry demand shifts here at about ₹20 more "
                    f"than today's fry profit after ₹3 extra spice, that is about ₹{_inr(impact)} over a similar 30 days. "
                    "Treat the rupees as a sizing aid, then watch the first weekend."
                ),
            )
        )
    if find_menu_match("Schezwan Chicken Fried Rice", names) is None and find_menu_match("Chicken Fried Rice", names):
        impact = _gap_impact(analysis, anchor="Chicken Fried Rice", price_lift=20, extra_cost=2, share=0.12)
        drafts.append(
            Draft(
                code="gap-schezwan-fried-rice",
                title="Add Schezwan Chicken Fried Rice on the same wok",
                category="menu_gap",
                priority=5,
                impact_inr=impact,
                impact_label="30-day estimate",
                body=(
                    "Same rice, chicken, egg, and oil. Schezwan sauce can start as chilli plus the masala you already stock — "
                    "do not open a new supplier for one plate. "
                    f"If 12% of chicken-fried-rice plates upgrade by ₹20 against ₹2 extra masala, "
                    f"that is about ₹{_inr(impact)} over a similar 30 days. Put it under the current fried rice, not as a new cuisine."
                ),
            )
        )
    if find_menu_match("Chilli Chicken", names) is None and _has_ingredient(analysis, "Chicken"):
        impact = _gap_impact(analysis, anchor="Chicken-65 Fry", price_lift=10, extra_cost=2, share=0.15)
        drafts.append(
            Draft(
                code="gap-chilli-chicken",
                title="Add Chilli Chicken from the chicken you already fry",
                category="menu_gap",
                priority=6,
                impact_inr=impact,
                impact_label="30-day estimate",
                body=(
                    "Chilli chicken uses the same chicken, ginger-garlic, and a hotter masala. "
                    "It gives parcel customers a gravy plate without biryani's hour-long cook. "
                    f"Sizing aid: 15% of Chicken-65 volume, ₹10 more on the ticket, ₹2 extra masala, "
                    f"about ₹{_inr(impact)} over 30 days like the last ones."
                ),
            )
        )
    if find_menu_match("Chicken Noodles", names) is None and find_menu_match("Chicken Fried Rice", names):
        impact = _gap_impact(analysis, anchor="Chicken Fried Rice", price_lift=10, extra_cost=6, share=0.1)
        drafts.append(
            Draft(
                code="gap-chicken-noodles",
                title="Offer Chicken Noodles once a noodle packet is in the store",
                category="menu_gap",
                priority=7,
                impact_inr=impact,
                impact_label="30-day estimate if priced ₹10 higher",
                body=(
                    "The wok, chicken, egg, and oil do not change. Noodles are the only extra bag if you do not already buy them — "
                    "so this is the one gap that may need a single new packet, not a new station. "
                    f"Price it ₹10 above chicken fried rice. A noodle portion is about ₹6 more than the rice in the current plate, "
                    f"so the extra profit is about ₹4 a plate. If 10% of fried-rice customers take noodles instead, "
                    f"that is about ₹{_inr(impact)} over 30 days like the last ones. "
                    "Keep the same ticket and you only gain a second choice, not extra profit. Log a real noodle bill before you trust the ₹6."
                ),
            )
        )
    return drafts


def _combo(analysis: Analysis) -> Draft | None:
    efr = _find(analysis, "Egg Fried Rice")
    c65 = _find(analysis, "Chicken 65", "Chicken-65")
    if not efr or not c65:
        return None
    half_prep = q2(D(c65.prep_cost) / D(2))
    combo_price = q2(D(efr.selling_price) + D(c65.selling_price) * D("0.55"))
    combo_cost = q2(D(efr.prep_cost) + half_prep)
    combo_profit = q2(combo_price - combo_cost)
    extra = q2(combo_profit - D(efr.profit))
    upgrades = D(efr.plates_30d) * D("0.25")
    impact = q2(upgrades * extra) if extra > 0 else q2(0)
    return Draft(
        code="combo-egg-rice-half-c65",
        title="Sell Egg Fried Rice + Half Chicken-65 as one line",
        category="combo",
        priority=8,
        impact_inr=float(impact),
        impact_label="if 25% of egg-rice plates upgrade",
        body=(
            f"You already cook both. A combo at ₹{_inr(combo_price)} (egg fried rice + about half a Chicken-65) "
            f"preps at about ₹{_inr(combo_cost)} and earns ₹{_inr(combo_profit)} per plate — "
            f"₹{_inr(extra)} more than egg fried rice alone at ₹{_inr(efr.selling_price)} "
            f"(₹{_inr(efr.profit)} profit). "
            f"If a quarter of the last 30 days of egg-fried-rice plates ({efr.plates_30d}) move up, "
            f"that is about ₹{_inr(impact)}. Print it as one line on the parcel card and in the WhatsApp broadcast. "
            f"Half portion means half the chicken, not a full ₹{_inr(c65.selling_price)} plate discounted."
        ),
    )


def _hours(analysis: Analysis) -> Draft | None:
    late = []
    for competitor in analysis.competitors:
        hours = competitor.opening_hours or ""
        folded = hours.lower().replace(" ", "")
        if "12am" in folded or "11pm" in folded or "midnight" in folded or "11:00pm" in folded:
            late.append(f"{competitor.name} ({hours})")
    if not late:
        return None
    own = (analysis.opening_hours or "").strip()
    own_folded = own.lower().replace(" ", "")
    if any(token in own_folded for token in ("12am", "11pm", "midnight", "1am")):
        return None
    # Two Friday-Sunday late sittings a week, 8 extra plates, average profit per plate.
    avg_profit = _avg_profit_per_plate(analysis)
    impact = q2(D(8) * D(avg_profit) * D(12))  # ~12 late evenings a month
    hours_note = (
        f"Your hours are still blank — set them so this advice can use your real close."
        if not own
        else f"Your saved hours are {own}."
    )
    return Draft(
        code="hours-late-service",
        title="Try a late Friday–Sunday close",
        category="hours",
        priority=9,
        impact_inr=float(impact),
        impact_label="if 8 extra plates on 12 evenings",
        body=(
            f"Nearby shops stay open late: {', '.join(late[:3])}. {hours_note} "
            f"A small Salem fast-food counter often does a second sitting after 9:30 PM, especially Friday to Sunday. "
            f"You do not need a new dish for it — fried rice and chicken-65 travel well at that hour. "
            f"Sizing aid: 8 extra plates on 12 evenings, at your recent profit per plate of ₹{_inr(avg_profit)}, "
            f"is about ₹{_inr(impact)} a month before any extra helper hour. If the helper costs more than that, keep the close where it is."
        ),
    )


def _whatsapp(analysis: Analysis) -> Draft | None:
    if analysis.total_plates_30d <= 0:
        return None
    share = analysis.whatsapp_plates_30d / analysis.total_plates_30d
    if share >= 0.2:
        return None
    avg_profit = _avg_profit_per_plate(analysis)
    # Move 5% of plates onto WhatsApp that might otherwise have been lost parcel calls.
    extra_plates = max(analysis.total_plates_30d * 0.05, 1)
    impact = q2(D(extra_plates) * D(avg_profit))
    number = analysis.whatsapp_number or "your WhatsApp Business number"
    return Draft(
        code="whatsapp-orders",
        title="Put a WhatsApp order link where customers already look",
        category="whatsapp",
        priority=10,
        impact_inr=float(impact),
        impact_label="if WhatsApp adds 5% more plates",
        body=(
            f"WhatsApp orders were {analysis.whatsapp_plates_30d} of {analysis.total_plates_30d} plates "
            f"in the last 30 days ({f2(share * 100)}%). "
            f"The click-to-chat link for {number} is ready in the growth kit — paste it on the Google listing, "
            f"the parcel sticker, and a card at the counter. "
            f"Assumption: 5% more plates than the last 30 days, at ₹{_inr(avg_profit)} profit each, "
            f"is about ₹{_inr(impact)}. Count a week of chats before you hire anyone to answer them."
        ),
    )


def _low_stock(analysis: Analysis) -> Draft | None:
    lows = [
        ingredient
        for ingredient in analysis.ingredients
        if D(ingredient.current_stock) <= D(ingredient.reorder_level)
    ]
    if not lows:
        return None
    bits = ", ".join(
        f"{item.name} ({_fmt_qty(item.current_stock, item.unit)}, reorder {_fmt_qty(item.reorder_level, item.unit)})"
        for item in lows
    )
    # One lost parcel-heavy day, rough: 30% of average daily profit.
    daily = q2(D(analysis.net_profit_30d) / D(30)) if analysis.net_profit_30d else q2(0)
    impact = q2(daily * D("0.3")) if daily > 0 else q2(0)
    return Draft(
        code="low-stock",
        title="Restock before a parcel hour runs dry",
        category="operations",
        priority=11,
        impact_inr=float(max(impact, 0)),
        impact_label="one short service, rough",
        body=(
            f"At or under the reorder line: {bits}. "
            f"Packaging or gas running out stops WhatsApp and parcel orders even when the wok is free. "
            f"A rough sizing: 30% of an average day's net profit is about ₹{_inr(impact)}. Buy the short items before the evening sitting."
        ),
    )


def _net_margin(analysis: Analysis) -> Draft | None:
    if analysis.turnover_30d <= 0:
        return None
    ratio = _net_margin_ratio(analysis)
    if ratio >= D("0.15"):
        return None
    return Draft(
        code="net-margin-watch",
        title="Net margin is thin once rent and staff are in",
        category="operations",
        priority=2,
        impact_inr=float(q2(D(analysis.turnover_30d) * (D("0.15") - ratio))),
        impact_label="to reach a 15% net margin",
        body=(
            f"Last 30 days: turnover ₹{_inr(analysis.turnover_30d)}, net profit ₹{_inr(analysis.net_profit_30d)} "
            f"({f2(ratio * 100)}% after prep cost, staff, rent share, electricity, and misc). "
            f"Food margin on a single plate can look healthy while the day is not. "
            f"Check the daily rent share (monthly rent ÷ 30) and whether staff cost fits this plate count "
            f"before you add a new dish."
        ),
    )


def _gap_impact(analysis: Analysis, anchor: str, price_lift: float, extra_cost: float, share: float) -> float:
    dish = _find(analysis, anchor)
    if dish is None or dish.plates_30d <= 0:
        # Fall back to any chicken plate count.
        plates = sum(item.plates_30d for item in analysis.dishes) or 0
        per = q2(D(price_lift) - D(extra_cost))
    else:
        plates = dish.plates_30d
        per = q2(D(price_lift) - D(extra_cost))
    if per <= 0 or plates <= 0:
        return 0.0
    return float(q2(D(plates) * D(share) * per))


def _avg_profit_per_plate(analysis: Analysis) -> float:
    plates = sum(dish.plates_30d for dish in analysis.dishes)
    profit = sum(D(dish.profit) * D(dish.plates_30d) for dish in analysis.dishes)
    if plates <= 0:
        return 0.0
    return f2(profit / D(plates))


def _net_margin_ratio(analysis: Analysis):
    if analysis.turnover_30d <= 0:
        return D(0)
    return D(analysis.net_profit_30d) / D(analysis.turnover_30d)


def _has_ingredient(analysis: Analysis, name: str) -> bool:
    return any(ingredient.name.lower() == name.lower() for ingredient in analysis.ingredients) or any(
        bit.ingredient.lower() == name.lower() for bit in _all_bits(analysis)
    )


def _all_bits(analysis: Analysis):
    for dish in analysis.dishes:
        yield from dish.recipe


def _slug(value: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "-" for ch in value).strip("-")


def _fmt_qty(quantity: float, unit: str) -> str:
    number = float(q2(quantity))
    if abs(number - int(number)) < 0.001:
        rendered = str(int(number))
    else:
        rendered = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{rendered} {unit}"


def _inr(value) -> str:
    amount = f2(value)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    whole, _, frac = f"{absolute:.2f}".partition(".")
    groups = []
    if len(whole) > 3:
        groups.append(whole[-3:])
        whole = whole[:-3]
        while whole:
            groups.append(whole[-2:])
            whole = whole[:-2]
        whole_fmt = ",".join(reversed(groups))
    else:
        whole_fmt = whole or "0"
    if frac == "00":
        return f"{sign}{whole_fmt}"
    return f"{sign}{whole_fmt}.{frac}"
