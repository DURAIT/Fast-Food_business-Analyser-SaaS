from datetime import date

from pydantic import BaseModel, Field

_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=_EMAIL, max_length=255)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=200)
    shop_name: str = Field(min_length=1, max_length=200)
    city: str = Field(default="", max_length=80)
    address: str = Field(default="", max_length=400)
    whatsapp_number: str = Field(default="", max_length=32)
    starter_menu: bool = False


class LoginIn(BaseModel):
    email: str = Field(pattern=_EMAIL, max_length=255)
    password: str = Field(min_length=1, max_length=72)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)


class ForgotPasswordIn(BaseModel):
    email: str = Field(pattern=_EMAIL, max_length=255)


class ResetPasswordIn(BaseModel):
    email: str = Field(pattern=_EMAIL, max_length=255)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)


class TwoFactorVerifyIn(BaseModel):
    challenge_token: str = Field(min_length=16, max_length=200)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class TwoFactorResendIn(BaseModel):
    challenge_token: str = Field(min_length=16, max_length=200)


class RecoveryEmailIn(BaseModel):
    recovery_email: str = Field(pattern=_EMAIL, max_length=255)


class OtpCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class DisableTwoFactorIn(BaseModel):
    current_password: str | None = Field(default=None, max_length=72)
    code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")


class ShopPatch(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=400)
    locality: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=80)
    opening_hours: str | None = Field(default=None, max_length=120)
    whatsapp_number: str | None = Field(default=None, max_length=32)
    maps_url: str | None = Field(default=None, max_length=500)


class IngredientIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=20)
    opening_stock: float = Field(default=0, ge=0)
    reorder_level: float = Field(default=0, ge=0)
    avg_unit_cost: float = Field(default=0, ge=0)


class IngredientPatch(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    opening_stock: float | None = Field(default=None, ge=0)
    reorder_level: float | None = Field(default=None, ge=0)
    avg_unit_cost: float | None = Field(default=None, ge=0)


class PurchaseIn(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=20)
    unit_cost: float = Field(ge=0)
    supplier: str = Field(default="", max_length=200)
    payment_mode: str = Field(pattern="^(cash|upi)$")
    purchased_on: date
    notes: str = Field(default="", max_length=400)


class MenuIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(default="other", max_length=40)
    selling_price: float = Field(ge=0)
    description: str = Field(default="", max_length=400)


class MenuPatch(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    category: str | None = Field(default=None, max_length=40)
    selling_price: float | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=400)
    is_active: bool | None = None


class RecipeLineIn(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=20)


class RecipePut(BaseModel):
    lines: list[RecipeLineIn]


class SaleLineIn(BaseModel):
    menu_item_id: int
    channel: str = Field(pattern="^(dine_in|parcel|whatsapp)$")
    plates: int = Field(ge=0, le=5000)


class ExpenseIn(BaseModel):
    category: str = Field(pattern="^(staff|rent|electricity|misc)$")
    amount: float = Field(ge=0)
    notes: str = Field(default="", max_length=300)


class DayPut(BaseModel):
    sale_date: date
    lines: list[SaleLineIn]
    expenses: list[ExpenseIn] = []


class WhatIfIn(BaseModel):
    ingredient_costs: dict[int, float] = {}
    selling_prices: dict[int, float] = {}
    as_of: date | None = None


class CompetitorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str = Field(default="", max_length=300)
    area: str = Field(default="", max_length=120)
    rating: float | None = Field(default=None, ge=0, le=5)
    review_count: int | None = Field(default=None, ge=0)
    opening_hours: str = Field(default="", max_length=120)
    focus_items: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=400)


class CompetitorPatch(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    area: str | None = Field(default=None, max_length=120)
    rating: float | None = Field(default=None, ge=0, le=5)
    review_count: int | None = Field(default=None, ge=0)
    opening_hours: str | None = Field(default=None, max_length=120)
    focus_items: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=400)


class PriceIn(BaseModel):
    competitor_id: int
    item_name: str = Field(min_length=1, max_length=160)
    their_price: float = Field(ge=0)
    our_price: float | None = Field(default=None, ge=0)
    notes: str = Field(default="", max_length=300)


class PricePatch(BaseModel):
    item_name: str | None = Field(default=None, max_length=160)
    their_price: float | None = Field(default=None, ge=0)
    our_price: float | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=300)


class StatusPatch(BaseModel):
    status: str = Field(pattern="^(todo|in_progress|done)$")
