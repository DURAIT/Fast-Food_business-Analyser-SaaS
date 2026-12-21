"""Salem locality benchmarks and the flagship shop's verified profile.

Demand scores are planning benchmarks for a neighbourhood non-veg fast-food
shop. They are not a paid footfall study and are not presented as measured
market share.
"""

from __future__ import annotations

SALT_AND_PEPPER = {
    "name": "Salt & pepper fastfood",
    "address": "M545+7F9, I Agraharam, Salem, Tamil Nadu 636001, India",
    "locality": "I Agraharam",
    "city": "Salem",
    "state": "Tamil Nadu",
    "pincode": "636001",
    "latitude": 11.6554965,
    "longitude": 78.1585614,
    "maps_url": "https://maps.app.goo.gl/JUgBsvDMgRif522Y7",
    "google_rating": 4.5,
    "google_review_count": 4,
    "whatsapp_number": "+91 9080034010",
    "opening_hours": "",
    "profile_source": "google_maps",
    "books_are_sample": True,
    "market_key": "salem",
}

# Real nearby listings supplied with the brief. Focus text is taken from the
# listing name, not from a scraped menu. Hours are included only where given.
SALEM_COMPETITORS = [
    {
        "name": "Aziz Biryani & Catering",
        "address": "256, Cherry Rd, Salem 636001",
        "area": "Cherry Road, Salem",
        "rating": 4.8,
        "review_count": 230,
        "opening_hours": "6 AM–10 PM",
        "focus_items": "Biryani, catering",
        "source": "google_maps",
        "notes": "Listed on Google Maps. Opens early, which covers a breakfast hour this shop may not.",
    },
    {
        "name": "A.M Biriyani and Fast Food",
        "address": "Peramanur, Salem 636007",
        "area": "Peramanur, Salem",
        "rating": 3.2,
        "review_count": 779,
        "opening_hours": "11 AM–11 PM",
        "focus_items": "Biryani, fast food",
        "source": "google_maps",
        "notes": "Highest review count nearby. Rating is the weak point — volume is not.",
    },
    {
        "name": "AlMinar Biriyani",
        "address": "Kumarasamipatti, Salem 636007",
        "area": "Kumarasamipatti, Salem",
        "rating": 3.9,
        "review_count": 242,
        "opening_hours": "11 AM–10 PM",
        "focus_items": "Biryani",
        "source": "google_maps",
        "notes": "Listed on Google Maps.",
    },
    {
        "name": "Thooyam - Biryani, Air Fried Chicken & Fast Food",
        "address": "Suramangalam, Salem 636005",
        "area": "Suramangalam, Salem",
        "rating": 4.5,
        "review_count": 44,
        "opening_hours": "11 AM–12 AM",
        "focus_items": "Biryani, air-fried chicken, fast food",
        "source": "google_maps",
        "notes": "Same 4.5★ band, open until midnight. Air-fried chicken is a stated focus on the listing.",
    },
    {
        "name": "RK BIRYANI FAST FOOD",
        "address": "Swaminathapuram, Salem 636009",
        "area": "Swaminathapuram, Salem",
        "rating": 4.3,
        "review_count": 19,
        "opening_hours": "",
        "focus_items": "Biryani, fast food",
        "source": "google_maps",
        "notes": "Hours were not provided with the listing snapshot.",
    },
    {
        "name": "Mr Food",
        "address": "Chinna Thirupathi, Salem 636008",
        "area": "Chinna Thirupathi, Salem",
        "rating": 5.0,
        "review_count": 187,
        "opening_hours": "",
        "focus_items": "Fast food",
        "source": "google_maps",
        "notes": "5.0★ with 187 reviews. Hours were not provided with the listing snapshot.",
    },
]

# Sample price benchmarks — editable, not scraped invoices.
SAMPLE_PRICE_COMPARISONS = [
    {
        "competitor": "Thooyam - Biryani, Air Fried Chicken & Fast Food",
        "item_name": "Chicken Fried Rice",
        "their_price": 150,
        "our_price": 140,
        "notes": "Sample benchmark price for comparison. Replace with a price you have actually seen.",
    },
    {
        "competitor": "A.M Biriyani and Fast Food",
        "item_name": "Chicken 65",
        "their_price": 140,
        "our_price": 160,
        "notes": "Sample benchmark. Their ticket may be a smaller portion — weigh a plate before you cut price.",
    },
    {
        "competitor": "Mr Food",
        "item_name": "Chicken Fried Rice",
        "their_price": 140,
        "our_price": 140,
        "notes": "Sample benchmark, same ticket as the seeded menu price.",
    },
    {
        "competitor": "Aziz Biryani & Catering",
        "item_name": "Chicken Biryani",
        "their_price": 190,
        "our_price": None,
        "notes": "Sample benchmark. This shop does not sell biryani yet, so there is no our-price.",
    },
]

DEMAND_BENCHMARKS = [
    {
        "item_name": "Chicken Biryani",
        "demand_score": 96,
        "margin_band": "45–60% food margin",
        "pantry_fit": "partial",
        "why": "The default non-veg order around Salem. Needs a biryani hand more than a new protein — chicken, rice, and masala are already on the purchase list.",
    },
    {
        "item_name": "Chicken Fried Rice",
        "demand_score": 90,
        "margin_band": "65–75% food margin",
        "pantry_fit": "full",
        "why": "Everyday wok plate. Parcel and WhatsApp friendly, and already the centre of this menu.",
    },
    {
        "item_name": "Chicken 65",
        "demand_score": 88,
        "margin_band": "60–70% food margin",
        "pantry_fit": "full",
        "why": "Side, starter, and combo anchor. Sells next to fried rice without a second station.",
    },
    {
        "item_name": "Chicken Noodles",
        "demand_score": 82,
        "margin_band": "65–75% food margin",
        "pantry_fit": "partial",
        "why": "Same wok, same chicken and egg. A noodle packet is the only extra bag if it is not already in the store room.",
    },
    {
        "item_name": "Chilli Chicken",
        "demand_score": 80,
        "margin_band": "60–70% food margin",
        "pantry_fit": "full",
        "why": "Dry or gravy, built from chicken, ginger-garlic, and chilli masala you already buy.",
    },
    {
        "item_name": "Egg Kothu Parotta",
        "demand_score": 76,
        "margin_band": "55–70% food margin",
        "pantry_fit": "new_ingredient",
        "why": "Late-night Salem favourite. Needs parotta, which is not in the current purchase list.",
    },
    {
        "item_name": "Pepper Chicken",
        "demand_score": 74,
        "margin_band": "60–72% food margin",
        "pantry_fit": "full",
        "why": "Fits the shop name. Pepper, chicken, and curry leaf — no new protein and an easy story for regulars.",
    },
    {
        "item_name": "Chicken Lollipop",
        "demand_score": 70,
        "margin_band": "55–68% food margin",
        "pantry_fit": "partial",
        "why": "Popular starter. Needs wingettes cut and a bit more fry time, not a new cuisine.",
    },
    {
        "item_name": "Grill Chicken",
        "demand_score": 66,
        "margin_band": "50–65% food margin",
        "pantry_fit": "new_equipment",
        "why": "Asked for, but a grill or tandoor is a real purchase. Do not add it until the wok menu is full.",
    },
]

MARKET_INTROS = {
    "salem": (
        "Salem non-veg fast-food demand benchmarks for a neighbourhood shop. "
        "Scores are planning estimates so you can see menu gaps. They are not measured footfall and not a paid market study."
    ),
    "generic": (
        "Typical non-veg fast-food checklist for a small Indian city. "
        "These scores are planning estimates, not a study of your locality. Use them to spot gaps, then trust your own counter."
    ),
}

# Ingredient catalogue shared by the flagship seed and the optional starter menu.
# Unit costs are sample Salem-area purchase prices an owner can overwrite the
# moment a real bill is logged.
FASTFOOD_INGREDIENTS = [
    {"name": "Chicken", "category": "Chicken", "unit": "kg", "reorder_level": 4, "sample_cost": 230},
    {"name": "Rice", "category": "Rice", "unit": "kg", "reorder_level": 8, "sample_cost": 52},
    {"name": "Eggs", "category": "Eggs", "unit": "piece", "reorder_level": 30, "sample_cost": 7},
    {"name": "Cooking Oil", "category": "Cooking Oil", "unit": "litre", "reorder_level": 3, "sample_cost": 155},
    {"name": "Ginger-Garlic Paste", "category": "Ginger-Garlic Paste", "unit": "kg", "reorder_level": 0.4, "sample_cost": 160},
    {"name": "Spices/Masala", "category": "Spices/Masala", "unit": "kg", "reorder_level": 0.3, "sample_cost": 420},
    {"name": "Vegetables", "category": "Vegetables", "unit": "kg", "reorder_level": 2, "sample_cost": 35},
    {"name": "LPG Gas", "category": "LPG Gas", "unit": "cylinder", "reorder_level": 1, "sample_cost": 1180},
    {"name": "Packaging", "category": "Packaging", "unit": "piece", "reorder_level": 100, "sample_cost": 2.5},
]

# quantity is in `unit`, converted into the ingredient unit at costing time.
FASTFOOD_RECIPES = {
    "Chicken Fried Rice": [
        ("Chicken", 80, "g"),
        ("Rice", 75, "g"),
        ("Eggs", 0.5, "piece"),
        ("Cooking Oil", 12, "ml"),
        ("Ginger-Garlic Paste", 8, "g"),
        ("Spices/Masala", 6, "g"),
        ("Vegetables", 40, "g"),
        ("LPG Gas", 0.0012, "cylinder"),
        ("Packaging", 0.6, "piece"),
    ],
    "Egg Fried Rice": [
        ("Rice", 80, "g"),
        ("Eggs", 1.5, "piece"),
        ("Cooking Oil", 12, "ml"),
        ("Ginger-Garlic Paste", 6, "g"),
        ("Spices/Masala", 5, "g"),
        ("Vegetables", 45, "g"),
        ("LPG Gas", 0.0011, "cylinder"),
        ("Packaging", 0.6, "piece"),
    ],
    "Chicken-65 Fry": [
        ("Chicken", 140, "g"),
        ("Eggs", 0.25, "piece"),
        ("Cooking Oil", 30, "ml"),
        ("Ginger-Garlic Paste", 10, "g"),
        ("Spices/Masala", 12, "g"),
        ("LPG Gas", 0.0015, "cylinder"),
        ("Packaging", 0.5, "piece"),
    ],
}

FASTFOOD_MENU = [
    {
        "name": "Chicken Fried Rice",
        "category": "rice",
        "selling_price": 140,
        "description": "Wok-fried rice with chicken, egg, and spices. Seeded selling price is a sample — edit it to your board price.",
    },
    {
        "name": "Egg Fried Rice",
        "category": "rice",
        "selling_price": 110,
        "description": "Egg-loaded fried rice, the lower ticket that should carry a combo. Sample price.",
    },
    {
        "name": "Chicken-65 Fry",
        "category": "fry",
        "selling_price": 160,
        "description": "Crisp chicken-65 for the plate or as a half portion beside fried rice. Sample price.",
    },
]

# Purchase rhythm for the 30-day sample books. Costs wobble slightly in the seeder.
# (interval_days, first_offset, ingredient, quantity, unit_cost, supplier, payment)
SALT_PURCHASE_PLAN = [
    (2, 0, "Chicken", 8, 220, "Salem Chicken Market", "upi"),
    (7, 1, "Rice", 25, 52, "Agraharam Rice Stores", "cash"),
    (3, 0, "Eggs", 120, 7, "Local egg vendor", "cash"),
    (6, 2, "Cooking Oil", 5, 155, "Oil agency", "upi"),
    (8, 3, "Ginger-Garlic Paste", 3, 160, "Masala shop", "upi"),
    (10, 4, "Spices/Masala", 3.5, 420, "Masala shop", "upi"),
    (3, 1, "Vegetables", 5, 35, "Local market", "cash"),
    (16, 0, "LPG Gas", 1, 1180, "HP Gas dealer", "upi"),
    (8, 2, "Packaging", 200, 2.5, "Packaging wholesale", "cash"),
]
