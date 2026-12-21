from app.models import Shop, User


def shop_payload(shop: Shop) -> dict:
    return {
        "id": shop.id,
        "name": shop.name,
        "address": shop.address or "",
        "locality": shop.locality or "",
        "city": shop.city or "",
        "state": shop.state or "",
        "pincode": shop.pincode or "",
        "latitude": shop.latitude,
        "longitude": shop.longitude,
        "maps_url": shop.maps_url or "",
        "google_rating": shop.google_rating,
        "google_review_count": shop.google_review_count,
        "whatsapp_number": shop.whatsapp_number or "",
        "opening_hours": shop.opening_hours or "",
        "profile_source": shop.profile_source,
        "books_are_sample": bool(shop.books_are_sample),
        "market_key": shop.market_key,
    }


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "recovery_email": user.recovery_email or "",
        "recovery_email_verified": bool(getattr(user, "recovery_email_verified", False)),
        "two_factor_enabled": bool(getattr(user, "two_factor_enabled", False)),
        "shop": shop_payload(user.shop),
    }


def sample_notice(shop: Shop) -> str:
    if shop.profile_source == "google_maps" and shop.books_are_sample:
        where = ", ".join(part for part in (shop.locality, f"{shop.city} {shop.pincode}".strip()) if part)
        return (
            f"The profile for {shop.name} is the verified Google listing"
            f"{f' ({where})' if where else ''}. "
            "Daily sales, purchase prices, recipe costs, competitor price comparisons, and demand scores "
            "are sample books — edit them to match your counter."
        )
    if shop.books_are_sample:
        return (
            f"{shop.name} is a sample tenant so you can see that one shop cannot open another's books. "
            "It is not a verified listing."
        )
    return ""
