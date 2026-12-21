import { FormEvent, useState } from "react";
import { ApiError, api } from "../api";
import { Banner, Button, Card, ErrorNote, Field, PageHeader, Spinner, inputClass } from "../components/ui";
import { formatDay, inr, qty, todayISO } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { Ingredient, MaterialsSummary, Purchase } from "../types";

export default function Materials() {
  const ingredients = useLoad<{ ingredients: Ingredient[] }>("/api/ingredients");
  const purchases = useLoad<{ purchases: Purchase[] }>("/api/purchases");
  const summary = useLoad<MaterialsSummary>("/api/materials/summary");
  const [form, setForm] = useState({
    ingredient_id: 0,
    quantity: "",
    unit: "kg",
    unit_cost: "",
    supplier: "",
    payment_mode: "upi",
    purchased_on: todayISO(),
    notes: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const rows = ingredients.data?.ingredients || [];
  const selected = rows.find((row) => row.id === Number(form.ingredient_id));
  const total = Number(form.quantity || 0) * Number(form.unit_cost || 0);

  function chooseIngredient(id: number) {
    const row = rows.find((item) => item.id === id);
    setForm((current) => ({ ...current, ingredient_id: id, unit: row?.unit || current.unit }));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/api/purchases", { method: "POST", body: JSON.stringify({ ...form, ingredient_id: Number(form.ingredient_id), quantity: Number(form.quantity), unit_cost: Number(form.unit_cost) }) });
      setForm((current) => ({ ...current, quantity: "", unit_cost: "", notes: "" }));
      ingredients.reload();
      purchases.reload();
      summary.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the bill");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (!confirm("Delete this bill? Stock and average cost will be recalculated.")) return;
    await api(`/api/purchases/${id}`, { method: "DELETE" });
    ingredients.reload();
    purchases.reload();
    summary.reload();
  }

  if (ingredients.loading || summary.loading) return <Spinner />;

  return (
    <div className="min-w-0">
      <PageHeader
        eyebrow="Store room"
        title="Raw materials"
        subtitle="Log each bill. The average price feeds plate prep cost. Latest price is the most recent bill."
      />
      {summary.data && summary.data.low_stock.length > 0 && (
        <Banner>
          Under the reorder line:{" "}
          {summary.data.low_stock.map((item) => `${item.name} (${qty(item.current_stock, item.unit)})`).join(", ")}.
        </Banner>
      )}
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <Card>
          <p className="text-xs uppercase tracking-wide text-stone-500">Spent today</p>
          <p className="font-display text-3xl">{inr(summary.data?.today_spend)}</p>
        </Card>
        <Card>
          <p className="text-xs uppercase tracking-wide text-stone-500">Spent this month</p>
          <p className="font-display text-3xl">{inr(summary.data?.month_spend)}</p>
        </Card>
        <Card>
          <p className="text-xs uppercase tracking-wide text-stone-500">Low items</p>
          <p className="font-display text-3xl">{summary.data?.low_stock.length ?? 0}</p>
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
        <Card>
          <h2 className="mb-3 font-display text-xl">This month by category</h2>
          <CategoryBars rows={summary.data?.by_category || []} />
        </Card>
        <Card>
          <h2 className="font-display text-xl">Log a purchase</h2>
          <form onSubmit={onSubmit} className="mt-3 grid gap-3 sm:grid-cols-2">
            <Field label="Ingredient">
              <select
                className={inputClass}
                value={form.ingredient_id}
                onChange={(event) => chooseIngredient(Number(event.target.value))}
                required
              >
                <option value={0}>Choose</option>
                {rows.map((row) => (
                  <option key={row.id} value={row.id}>
                    {row.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Date">
              <input className={inputClass} type="date" value={form.purchased_on} onChange={(e) => setForm({ ...form, purchased_on: e.target.value })} />
            </Field>
            <Field label="Quantity">
              <input className={inputClass} inputMode="decimal" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} required />
            </Field>
            <Field label="Unit">
              <input className={inputClass} value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} />
            </Field>
            <Field label="Unit cost (₹)">
              <input className={inputClass} inputMode="decimal" value={form.unit_cost} onChange={(e) => setForm({ ...form, unit_cost: e.target.value })} required />
            </Field>
            <Field label="Payment">
              <select className={inputClass} value={form.payment_mode} onChange={(e) => setForm({ ...form, payment_mode: e.target.value })}>
                <option value="upi">UPI</option>
                <option value="cash">Cash</option>
              </select>
            </Field>
            <Field label="Supplier">
              <input className={inputClass} value={form.supplier} onChange={(e) => setForm({ ...form, supplier: e.target.value })} />
            </Field>
            <div className="flex items-end">
              <p className="text-sm text-stone-600">
                Bill total <span className="font-semibold text-ink">{inr(total)}</span>
                {selected ? ` · stock now ${qty(selected.current_stock, selected.unit)}` : ""}
              </p>
            </div>
            <div className="sm:col-span-2">
              <ErrorNote>{error}</ErrorNote>
              <Button type="submit" disabled={busy} className="mt-2 w-full sm:w-auto">
                {busy ? "Saving…" : "Add to the ledger"}
              </Button>
            </div>
          </form>
        </Card>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {rows.map((item) => (
          <Card key={item.id} className={item.is_low ? "border-amber-300" : ""}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs uppercase tracking-wide text-stone-500">{item.category}</p>
                <h3 className="font-display text-2xl">{item.name}</h3>
              </div>
              {item.is_low && <span className="rounded-full bg-amber-100 px-2 py-1 text-xs font-semibold text-amber-950">Low</span>}
            </div>
            <p className="mt-2 text-sm">In stock {qty(item.current_stock, item.unit)}</p>
            <p className="text-sm text-stone-600">Reorder at {qty(item.reorder_level, item.unit)}</p>
            <p className="mt-2 text-sm">
              Avg {inr(item.avg_unit_cost)}/{item.unit}
              <span className={item.cost_spike ? "text-chili" : "text-stone-500"}> · latest {inr(item.latest_unit_cost)}</span>
            </p>
            {item.cost_spike && <p className="mt-1 text-xs text-chili">Latest bill is more than 8% above your average.</p>}
          </Card>
        ))}
      </div>
      <Card className="mt-4">
        <h2 className="font-display text-xl">Recent bills</h2>
        <ul className="mt-2 divide-y divide-line">
          {(purchases.data?.purchases || []).slice(0, 20).map((purchase) => (
            <li key={purchase.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <div>
                <p className="font-semibold">
                  {purchase.ingredient_name} · {qty(purchase.quantity, purchase.unit)}
                </p>
                <p className="text-stone-500">
                  {formatDay(purchase.purchased_on)} · {purchase.supplier || "No supplier"} · {purchase.payment_mode.toUpperCase()} · {inr(purchase.unit_cost)}/{purchase.unit}
                </p>
                {purchase.notes && <p className="text-xs text-amber-900">{purchase.notes}</p>}
              </div>
              <div className="flex items-center gap-3">
                <span className="font-semibold">{inr(purchase.total_cost)}</span>
                <button className="inline-flex min-h-11 items-center px-2 text-sm font-semibold text-chili" onClick={() => remove(purchase.id)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function CategoryBars({ rows }: { rows: { category: string; amount: number }[] }) {
  const max = Math.max(1, ...rows.map((row) => row.amount));
  if (rows.length === 0) return <p className="text-sm text-stone-500">No bills this month yet.</p>;
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.category}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span className="font-medium">{row.category}</span>
            <span className="text-stone-600">{inr(row.amount)}</span>
          </div>
          <div className="h-2 rounded-full bg-stone-100">
            <div className="h-full rounded-full bg-saffron" style={{ width: `${(row.amount / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
