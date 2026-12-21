import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, api } from "../api";
import { Banner, Button, Card, ErrorNote, Field, PageHeader, Spinner, inputClass } from "../components/ui";
import { inr } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { Competitor, DemandItem, Locality as LocalityProfile } from "../types";

export default function Locality() {
  const profile = useLoad<LocalityProfile>("/api/locality");
  const rivals = useLoad<{ competitors: Competitor[] }>("/api/competitors");
  const demand = useLoad<{ intro: string; market_key: string; items: DemandItem[] }>("/api/demand");
  const [hours, setHours] = useState<string | null>(null);
  const [error, setError] = useState("");

  if (profile.loading || rivals.loading || demand.loading) return <Spinner />;
  if (!profile.data || !demand.data) return <p className="text-sm text-red-800">{profile.error || demand.error}</p>;
  const shop = profile.data;
  const competitors = rivals.data?.competitors || [];
  const chart = [
    { name: "You", fullName: shop.shop_name, reviews: shop.google_review_count ?? 0, you: true },
    ...competitors.map((row) => ({ name: shortName(row.name), fullName: row.name, reviews: row.review_count ?? 0, you: false })),
  ];
  const reviewMax = Math.max(1, ...chart.map((row) => row.reviews));
  const onMenu = demand.data.items.filter((item) => item.gap_group === "on_menu");
  const pantry = demand.data.items.filter((item) => item.gap_group === "pantry");
  const harder = demand.data.items.filter((item) => item.gap_group === "needs_more");
  const hoursValue = hours ?? shop.opening_hours;

  async function saveHours() {
    setError("");
    try {
      await api("/api/shop", { method: "PATCH", body: JSON.stringify({ opening_hours: hoursValue }) });
      profile.reload();
      setHours(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save hours");
    }
  }

  return (
    <div className="min-w-0">
      <PageHeader
        eyebrow={shop.profile_source === "google_maps" ? "Verified Google listing" : "Locality"}
        title={shop.locality ? `${shop.locality}, ${shop.city}` : shop.city || "Your area"}
        subtitle={shop.address}
      />
      <Banner tone="info">{demand.data.intro}</Banner>
      <div className="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
        <Card>
          <p className="text-xs uppercase tracking-wide text-stone-500">Your listing</p>
          <p className="mt-1 font-display text-4xl">
            {shop.google_rating ?? "—"}★ <span className="text-2xl text-stone-500">{shop.google_review_count ?? 0} reviews</span>
          </p>
          <p className="mt-2 text-sm text-stone-600">
            Nearby shops in this book have as many as {Math.max(0, ...competitors.map((row) => row.review_count ?? 0))} reviews.
            The rating is already strong. The missing piece is how many people have said so.
          </p>
          {shop.maps_url && (
            <a href={shop.maps_url} target="_blank" rel="noreferrer" className="mt-3 inline-flex min-h-11 items-center font-semibold text-chili">
              Open Google Maps
            </a>
          )}
          <div className="mt-4">
            <Field label="Your service hours">
              <input className={inputClass} value={hoursValue} placeholder="Example: 12 PM–10 PM" onChange={(e) => setHours(e.target.value)} />
            </Field>
            <Button className="mt-2" tone="quiet" onClick={saveHours}>
              Save hours
            </Button>
            <p className="mt-1 text-xs text-stone-500">Left blank on the flagship shop because the listing snapshot did not include hours. Several neighbours close at 11 PM or midnight.</p>
            <ErrorNote>{error}</ErrorNote>
          </div>
        </Card>
        <Card>
          <h2 className="mb-2 font-display text-xl">Review counts</h2>
          <ul className="space-y-3 md:hidden">
            {chart.map((row) => (
              <li key={row.fullName}>
                <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 break-words font-medium">{row.fullName}</span>
                  <span className="shrink-0 text-stone-600">{row.reviews}</span>
                </div>
                <div className="h-2.5 rounded-full bg-stone-100">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${(row.reviews / reviewMax) * 100}%`, background: row.you ? "#e07a2f" : "#a8a29e" }}
                  />
                </div>
              </li>
            ))}
          </ul>
          <div className="hidden h-72 w-full min-w-0 overflow-hidden md:block">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart} layout="vertical" margin={{ left: 8 }}>
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="reviews" radius={[0, 8, 8, 0]}>
                  {chart.map((row) => (
                    <Cell key={row.name} fill={row.you ? "#e07a2f" : "#a8a29e"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <h2 className="mb-2 mt-6 font-display text-2xl">Nearby shops</h2>
      <div className="grid gap-3 lg:grid-cols-2">
        {competitors.map((row) => (
          <Card key={row.id}>
            <div className="flex items-start justify-between gap-2">
              <h3 className="font-display text-xl leading-tight">{row.name}</h3>
              <span className="text-sm font-semibold">{row.rating ?? "—"}★</span>
            </div>
            <p className="text-sm text-stone-600">{row.address}</p>
            <p className="mt-1 text-sm">
              {row.review_count ?? 0} reviews {row.opening_hours ? `· ${row.opening_hours}` : "· hours not in the snapshot"}
            </p>
            <p className="text-sm text-stone-600">Focus, from the listing name: {row.focus_items || "—"}</p>
            <p className="mt-1 text-xs text-stone-500">
              {row.source === "google_maps" ? "From the Google Maps snapshot supplied with this shop." : "Added by the shop."} {row.notes}
            </p>
            <a className="mt-2 inline-flex min-h-11 items-center text-sm font-semibold text-chili" href={row.maps_search_url} target="_blank" rel="noreferrer">
              Search on Maps
            </a>
          </Card>
        ))}
      </div>
      <AddCompetitor onAdded={rivals.reload} />

      <h2 className="mb-2 mt-6 font-display text-2xl">Price comparisons</h2>
      <p className="mb-2 text-sm text-stone-600">Seeded rows are sample benchmarks, not scraped invoices. Edit them when you see a real price.</p>
      <Card>
        <ul className="divide-y divide-line text-sm">
          {competitors.flatMap((row) =>
            row.prices.map((price) => (
              <li key={price.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="font-semibold">
                    {price.item_name} · {row.name}
                    {price.is_sample ? " · sample" : ""}
                  </p>
                  <p className="text-xs text-stone-500">{price.notes}</p>
                </div>
                <p>
                  Theirs {inr(price.their_price)}
                  {price.our_price != null ? ` · ours ${inr(price.our_price)}` : " · not on our menu"}
                </p>
              </li>
            )),
          )}
        </ul>
        <PriceForm competitors={competitors} onAdded={rivals.reload} />
      </Card>

      <h2 className="mb-2 mt-6 font-display text-2xl">Non-veg demand & menu gaps</h2>
      <div className="grid gap-3 lg:grid-cols-3">
        <GapColumn title="Already on your menu" items={onMenu} />
        <GapColumn title="High-demand gaps from today’s pantry" items={pantry} cta />
        <GapColumn title="Needs something you don’t buy yet" items={harder} />
      </div>
    </div>
  );
}

function GapColumn({ title, items, cta = false }: { title: string; items: DemandItem[]; cta?: boolean }) {
  return (
    <Card>
      <h3 className="font-display text-lg">{title}</h3>
      <ul className="mt-3 space-y-3">
        {items.map((item) => (
          <li key={item.item_name}>
            <div className="flex items-baseline justify-between gap-2">
              <p className="font-semibold">{item.item_name}</p>
              <p className="text-xs text-stone-500">Demand {item.demand_score}</p>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-stone-100">
              <div className="h-full rounded-full bg-saffron" style={{ width: `${item.demand_score}%` }} />
            </div>
            <p className="mt-1 text-xs text-stone-600">{item.why}</p>
            <p className="text-xs text-stone-400">{item.margin_band} · benchmark, not a quote</p>
            {item.matched_menu_item && <p className="text-xs text-leaf">Matched to {item.matched_menu_item}</p>}
            {cta && (
              <Link to={`/menu?suggest=${encodeURIComponent(item.item_name)}`} className="inline-flex min-h-11 items-center text-sm font-semibold text-chili">
                Add to menu
              </Link>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function AddCompetitor({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", address: "", rating: "", review_count: "", opening_hours: "", focus_items: "" });
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api("/api/competitors", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          address: form.address,
          rating: form.rating ? Number(form.rating) : null,
          review_count: form.review_count ? Number(form.review_count) : null,
          opening_hours: form.opening_hours,
          focus_items: form.focus_items,
        }),
      });
      setForm({ name: "", address: "", rating: "", review_count: "", opening_hours: "", focus_items: "" });
      setOpen(false);
      onAdded();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add");
    }
  }

  if (!open) {
    return (
      <Button className="mt-3" tone="quiet" onClick={() => setOpen(true)}>
        Add a shop you watch
      </Button>
    );
  }
  return (
    <Card className="mt-3">
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <Field label="Name">
          <input className={inputClass} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
        </Field>
        <Field label="Address">
          <input className={inputClass} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
        </Field>
        <Field label="Rating">
          <input className={inputClass} value={form.rating} onChange={(e) => setForm({ ...form, rating: e.target.value })} />
        </Field>
        <Field label="Reviews">
          <input className={inputClass} value={form.review_count} onChange={(e) => setForm({ ...form, review_count: e.target.value })} />
        </Field>
        <Field label="Hours">
          <input className={inputClass} value={form.opening_hours} onChange={(e) => setForm({ ...form, opening_hours: e.target.value })} />
        </Field>
        <Field label="Focus">
          <input className={inputClass} value={form.focus_items} onChange={(e) => setForm({ ...form, focus_items: e.target.value })} />
        </Field>
        <div className="sm:col-span-2">
          <ErrorNote>{error}</ErrorNote>
          <Button type="submit">Save competitor</Button>
        </div>
      </form>
    </Card>
  );
}

function PriceForm({ competitors, onAdded }: { competitors: Competitor[]; onAdded: () => void }) {
  const [form, setForm] = useState({ competitor_id: competitors[0]?.id || 0, item_name: "", their_price: "", our_price: "" });
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api("/api/competitor-prices", {
        method: "POST",
        body: JSON.stringify({
          competitor_id: Number(form.competitor_id),
          item_name: form.item_name,
          their_price: Number(form.their_price),
          our_price: form.our_price ? Number(form.our_price) : null,
        }),
      });
      setForm({ ...form, item_name: "", their_price: "", our_price: "" });
      onAdded();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the price");
    }
  }

  return (
    <form onSubmit={submit} className="mt-3 grid gap-2 border-t border-line pt-3 sm:grid-cols-5">
      <select className={inputClass} value={form.competitor_id} onChange={(e) => setForm({ ...form, competitor_id: Number(e.target.value) })}>
        {competitors.map((row) => (
          <option key={row.id} value={row.id}>
            {shortName(row.name)}
          </option>
        ))}
      </select>
      <input className={inputClass} placeholder="Item" value={form.item_name} onChange={(e) => setForm({ ...form, item_name: e.target.value })} required />
      <input className={inputClass} inputMode="decimal" placeholder="Their ₹" value={form.their_price} onChange={(e) => setForm({ ...form, their_price: e.target.value })} required />
      <input className={inputClass} inputMode="decimal" placeholder="Our ₹" value={form.our_price} onChange={(e) => setForm({ ...form, our_price: e.target.value })} />
      <Button type="submit">Add price</Button>
      <div className="sm:col-span-5">
        <ErrorNote>{error}</ErrorNote>
      </div>
    </form>
  );
}

function shortName(name: string): string {
  return name.length > 18 ? `${name.slice(0, 16)}…` : name;
}
