export interface Shop {
  id: number;
  name: string;
  address: string;
  locality: string;
  city: string;
  state: string;
  pincode: string;
  latitude: number | null;
  longitude: number | null;
  maps_url: string;
  google_rating: number | null;
  google_review_count: number | null;
  whatsapp_number: string;
  opening_hours: string;
  profile_source: string;
  books_are_sample: boolean;
  market_key: string;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  recovery_email?: string;
  recovery_email_verified?: boolean;
  two_factor_enabled?: boolean;
  shop: Shop;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface TwoFactorChallenge {
  requires_2fa: true;
  challenge_token: string;
  destination_masked: string;
  expires_in_seconds: number;
  resend_after_seconds: number;
  dev_otp?: string;
}

export type LoginResult = AuthResponse | TwoFactorChallenge;

export function isTwoFactorChallenge(result: LoginResult): result is TwoFactorChallenge {
  return "requires_2fa" in result && result.requires_2fa === true;
}

export interface SecurityStatus {
  email: string;
  recovery_email: string;
  recovery_email_verified: boolean;
  suggested_recovery_email: string;
  two_factor_enabled: boolean;
  two_factor_destination_masked: string;
  smtp_configured: boolean;
}

export interface TopDish {
  name: string;
  plates: number;
  turnover: number;
}

export interface Dashboard {
  as_of: string;
  shop: Shop;
  notice: string;
  kpis: {
    turnover: number;
    raw_material_spend: number;
    prep_cost: number;
    operating_expenses: number;
    net_profit: number;
    net_margin_pct: number;
    yesterday_turnover: number;
    yesterday_net_profit: number;
    mtd_turnover: number;
    mtd_net_profit: number;
    month_end_projection: number;
    month_end_net_projection: number;
    days_elapsed: number;
    days_in_month: number;
    month_label: string;
    top_dish: TopDish | null;
    channels: Record<string, number>;
    plates: number;
  };
  series: { date: string; turnover: number; prep_cost: number; net_profit: number }[];
  monthly: { label: string; year: number; month: number; turnover: number; net_profit: number; prep_cost: number }[];
  dishes: DishTotal[];
  low_stock: Ingredient[];
  whatsapp: { url: string; text: string };
}

export interface DishTotal {
  menu_item_id: number;
  name: string;
  plates: number;
  turnover: number;
  prep_cost: number;
  profit: number;
  margin_pct: number;
  profit_per_plate: number;
}

export interface Ingredient {
  id: number;
  name: string;
  category: string;
  unit: string;
  opening_stock: number;
  reorder_level: number;
  avg_unit_cost: number;
  latest_unit_cost: number;
  current_stock: number;
  is_low: boolean;
  cost_spike: boolean;
}

export interface Purchase {
  id: number;
  ingredient_id: number;
  ingredient_name: string;
  category: string;
  quantity: number;
  unit: string;
  unit_cost: number;
  total_cost: number;
  supplier: string;
  payment_mode: string;
  purchased_on: string;
  notes: string;
}

export interface MaterialsSummary {
  as_of: string;
  today_spend: number;
  month_spend: number;
  by_category: { category: string; amount: number }[];
  low_stock: Ingredient[];
}

export interface RecipeLine {
  id?: number;
  ingredient_id: number;
  ingredient_name: string;
  category: string;
  quantity: number;
  unit: string;
  ingredient_unit: string;
  unit_cost: number;
  base_quantity: number;
  line_cost: number;
}

export interface MenuItem {
  id: number;
  name: string;
  category: string;
  selling_price: number;
  description: string;
  is_active: boolean;
  is_sample_price: boolean;
  prep_cost: number;
  profit_per_plate: number;
  gross_margin_pct: number;
  recipe: RecipeLine[];
}

export interface WhatIf {
  as_of: string;
  basis: string;
  dishes: {
    menu_item_id: number;
    name: string;
    plates_30d: number;
    selling_price: number;
    new_selling_price: number;
    prep_cost: number;
    new_prep_cost: number;
    profit_per_plate: number;
    new_profit_per_plate: number;
    gross_margin_pct: number;
    new_gross_margin_pct: number;
  }[];
  profit_30d_now: number;
  profit_30d_if: number;
  profit_delta: number;
}

export interface DayBook {
  sale_date: string;
  lines: {
    menu_item_id: number;
    menu_item_name: string;
    channel: string;
    plates: number;
    unit_price: number;
    unit_prep_cost: number;
  }[];
  expenses: { category: string; amount: number; notes: string }[];
  suggested_expenses: { category: string; amount: number; notes: string }[];
  suggestion_note: string;
  pnl: DayPnl;
}

export interface DayPnl {
  date: string;
  turnover: number;
  prep_cost: number;
  operating_expenses: number;
  raw_material_spend: number;
  net_profit: number;
  net_margin_pct: number;
  plates: number;
  top_dish: TopDish | null;
  expenses: Record<string, number>;
}

export interface MonthLedger {
  year: number;
  month: number;
  label: string;
  days_in_month: number;
  days_elapsed: number;
  days: DayPnl[];
  turnover: number;
  prep_cost: number;
  operating_expenses: number;
  raw_material_spend: number;
  net_profit: number;
  net_margin_pct: number;
  projection_turnover: number;
  projection_net_profit: number;
}

export interface CompetitorPrice {
  id: number;
  item_name: string;
  their_price: number;
  our_price: number | null;
  is_sample: boolean;
  notes: string;
}

export interface Competitor {
  id: number;
  name: string;
  address: string;
  area: string;
  rating: number | null;
  review_count: number | null;
  opening_hours: string;
  focus_items: string;
  source: string;
  notes: string;
  maps_search_url: string;
  prices: CompetitorPrice[];
}

export interface Locality {
  shop_name: string;
  address: string;
  locality: string;
  city: string;
  state: string;
  pincode: string;
  latitude: number | null;
  longitude: number | null;
  maps_url: string;
  google_rating: number | null;
  google_review_count: number | null;
  opening_hours: string;
  profile_source: string;
  whatsapp_number: string;
}

export interface DemandItem {
  item_name: string;
  demand_score: number;
  margin_band: string;
  pantry_fit: string;
  why: string;
  on_menu: boolean;
  matched_menu_item: string | null;
  gap_group: "on_menu" | "pantry" | "needs_more";
  is_benchmark: boolean;
}

export interface Recommendation {
  id: number;
  code: string;
  title: string;
  category: string;
  body: string;
  impact_inr: number;
  impact_label: string;
  priority: number;
  status: "todo" | "in_progress" | "done";
  source: string;
}

export interface GrowthKit {
  whatsapp_number: string;
  order_link: string;
  order_text: string;
  broadcast_text: string;
  review_text: string;
  maps_url: string;
  review_count: number | null;
  rating: number | null;
  competitor_review_counts: number[];
  notice: string;
}

export const CHANNELS = [
  { id: "dine_in", label: "Dine-in" },
  { id: "parcel", label: "Parcel" },
  { id: "whatsapp", label: "WhatsApp" },
] as const;

export const EXPENSES = [
  { id: "staff", label: "Staff" },
  { id: "rent", label: "Rent share" },
  { id: "electricity", label: "Electricity" },
  { id: "misc", label: "Misc" },
] as const;
