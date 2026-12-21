import { FormEvent, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { Banner, Button, Card, ErrorNote, Field, PageHeader, Spinner, inputClass } from "../components/ui";
import { inr, pct, todayISO } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { Ingredient, MenuItem, WhatIf } from "../types";

const UNITS: Record<string, string[]> = {
  kg: ["g", "kg"],
  g: ["g", "kg"],
  litre: ["ml", "litre"],
  ml: ["ml", "litre"],
  piece: ["piece"],
  cylinder: ["cylinder"],
};

export default function MenuPage() {
  const [params] = useSearchParams();
  const suggested = params.get("suggest") || "";
  const menu = useLoad<{ items: MenuItem[] }>("/api/menu");
  const ingredients = useLoad<{ ingredients: Ingredient[] }>("/api/ingredients");
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [draftName, setDraftName] = useState(suggested);
  const [draftPrice, setDraftPrice] = useState("");

  async function addDish(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("/api/menu", {
        method: "POST",
        body: JSON.stringify({ name: draftName, selling_price: Number(draftPrice || 0), category: "other" }),
      });
      setDraftName("");
      setDraftPrice("");
      menu.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add the dish");
    }
  }

  if (menu.loading) return <Spinner />;
  const items = menu.data?.items || [];

  return (
    <div className="min-w-0">
      <PageHeader
        eyebrow="Plate cost"
        title="Menu & margins"
        subtitle="Each line is converted into the ingredient’s purchase unit and multiplied by the average bill. Gas and packaging sit inside prep cost."
      />
      {items.some((item) => item.is_sample_price) && (
        <Banner>Prices marked sample are starting points. Change a price and it becomes your board price.</Banner>
      )}
      <div className="space-y-3">
        {items.map((item) => (
          <DishCard
            key={item.id}
            item={item}
            open={open === item.id}
            onToggle={() => setOpen(open === item.id ? null : item.id)}
            ingredients={ingredients.data?.ingredients || []}
            onChange={menu.reload}
          />
        ))}
      </div>
      <Card className="mt-4">
        <h2 className="font-display text-xl">Add a dish</h2>
        <form onSubmit={addDish} className="mt-3 grid gap-3 sm:grid-cols-[1fr_160px_auto]">
          <input className={inputClass} placeholder="Pepper Chicken" value={draftName} onChange={(e) => setDraftName(e.target.value)} required />
          <input className={inputClass} inputMode="decimal" placeholder="Selling price ₹" value={draftPrice} onChange={(e) => setDraftPrice(e.target.value)} required />
          <Button type="submit">Add</Button>
        </form>
        <ErrorNote>{error}</ErrorNote>
      </Card>
      <WhatIfPanel items={items.filter((item) => item.is_active)} ingredients={ingredients.data?.ingredients || []} />
    </div>
  );
}

function DishCard({
  item,
  open,
  onToggle,
  ingredients,
  onChange,
}: {
  item: MenuItem;
  open: boolean;
  onToggle: () => void;
  ingredients: Ingredient[];
  onChange: () => void;
}) {
  const [price, setPrice] = useState(String(item.selling_price));
  const [lines, setLines] = useState(item.recipe.map((line) => ({ ingredient_id: line.ingredient_id, quantity: String(line.quantity), unit: line.unit })));
  const [error, setError] = useState("");

  useEffect(() => {
    setPrice(String(item.selling_price));
    setLines(item.recipe.map((line) => ({ ingredient_id: line.ingredient_id, quantity: String(line.quantity), unit: line.unit })));
  }, [item]);

  async function savePrice() {
    setError("");
    try {
      await api(`/api/menu/${item.id}`, { method: "PATCH", body: JSON.stringify({ selling_price: Number(price) }) });
      onChange();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the price");
    }
  }

  async function saveRecipe() {
    setError("");
    try {
      await api(`/api/menu/${item.id}/recipe`, {
        method: "PUT",
        body: JSON.stringify({
          lines: lines
            .filter((line) => Number(line.quantity) > 0 && line.ingredient_id)
            .map((line) => ({ ingredient_id: Number(line.ingredient_id), quantity: Number(line.quantity), unit: line.unit })),
        }),
      });
      onChange();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the recipe");
    }
  }

  return (
    <Card>
      <button className="flex min-h-11 w-full items-start justify-between gap-3 text-left" onClick={onToggle}>
        <div>
          <h2 className="font-display text-2xl">{item.name}</h2>
          <p className="text-sm text-stone-500">
            Prep {inr(item.prep_cost)} · profit {inr(item.profit_per_plate)} · {pct(item.gross_margin_pct)} food margin
            {item.is_sample_price ? " · sample price" : ""}
          </p>
        </div>
        <div className="text-right">
          <p className="font-display text-2xl">{inr(item.selling_price)}</p>
          <p className="text-xs text-stone-400">{open ? "Close" : "Edit recipe"}</p>
        </div>
      </button>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-stone-100">
        <div className="h-full bg-leaf" style={{ width: `${Math.max(0, Math.min(100, item.gross_margin_pct))}%` }} />
      </div>
      {!open && (
        <ul className="mt-3 grid gap-1 text-sm text-stone-600 sm:grid-cols-2">
          {item.recipe.map((line) => (
            <li key={`${line.ingredient_id}-${line.unit}`}>
              {line.ingredient_name}: {line.quantity} {line.unit} · {inr(line.line_cost)}
            </li>
          ))}
        </ul>
      )}
      {open && (
        <div className="mt-4 space-y-3">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Selling price ₹">
              <input className={inputClass} inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} />
            </Field>
            <Button tone="ink" onClick={savePrice}>
              Save price
            </Button>
          </div>
          {lines.map((line, index) => {
            const ingredient = ingredients.find((row) => row.id === Number(line.ingredient_id));
            const units = UNITS[ingredient?.unit || "kg"] || ["g", "kg", "ml", "litre", "piece", "cylinder"];
            return (
              <div key={index} className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_5.5rem_6.5rem_auto] sm:items-center">
                <select
                  className={inputClass}
                  value={line.ingredient_id}
                  onChange={(event) => {
                    const next = [...lines];
                    const id = Number(event.target.value);
                    const chosen = ingredients.find((row) => row.id === id);
                    next[index] = { ...line, ingredient_id: id, unit: chosen?.unit || line.unit };
                    setLines(next);
                  }}
                >
                  <option value={0}>Ingredient</option>
                  {ingredients.map((row) => (
                    <option key={row.id} value={row.id}>
                      {row.name}
                    </option>
                  ))}
                </select>
                <div className="grid grid-cols-[minmax(0,1fr)_6.5rem_auto] gap-2 sm:contents">
                  <input
                    className={inputClass}
                    inputMode="decimal"
                    value={line.quantity}
                    onChange={(event) => {
                      const next = [...lines];
                      next[index] = { ...line, quantity: event.target.value };
                      setLines(next);
                    }}
                  />
                  <select
                    className={inputClass}
                    value={line.unit}
                    onChange={(event) => {
                      const next = [...lines];
                      next[index] = { ...line, unit: event.target.value };
                      setLines(next);
                    }}
                  >
                    {units.map((unit) => (
                      <option key={unit}>{unit}</option>
                    ))}
                  </select>
                  <button
                    className="inline-flex min-h-11 items-center justify-center rounded-xl px-2 text-xs font-semibold text-chili"
                    onClick={() => setLines(lines.filter((_, i) => i !== index))}
                  >
                    Remove
                  </button>
                </div>
              </div>
            );
          })}
          <div className="flex flex-wrap gap-2">
            <Button tone="quiet" onClick={() => setLines([...lines, { ingredient_id: 0, quantity: "", unit: "g" }])}>
              Add ingredient
            </Button>
            <Button onClick={saveRecipe}>Save recipe</Button>
          </div>
          <ErrorNote>{error}</ErrorNote>
        </div>
      )}
    </Card>
  );
}

function WhatIfPanel({ items, ingredients }: { items: MenuItem[]; ingredients: Ingredient[] }) {
  const drivers = useMemo(
    () => ingredients.filter((item) => ["Chicken", "Cooking Oil", "Eggs", "Rice"].includes(item.name)),
    [ingredients],
  );
  const [costs, setCosts] = useState<Record<number, string>>({});
  const [prices, setPrices] = useState<Record<number, string>>({});
  const [result, setResult] = useState<WhatIf | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const chicken = drivers.find((item) => item.name === "Chicken");
  const chickenValue = chicken ? Number(costs[chicken.id] || chicken.avg_unit_cost) : 0;

  async function run(nextCosts = costs, nextPrices = prices) {
    setBusy(true);
    setError("");
    try {
      const ingredient_costs: Record<string, number> = {};
      for (const item of drivers) {
        const raw = nextCosts[item.id];
        if (raw !== undefined && raw !== "" && Number(raw) !== item.avg_unit_cost) ingredient_costs[String(item.id)] = Number(raw);
      }
      const selling_prices: Record<string, number> = {};
      for (const item of items) {
        const raw = nextPrices[item.id];
        if (raw !== undefined && raw !== "" && Number(raw) !== item.selling_price) selling_prices[String(item.id)] = Number(raw);
      }
      const body = await api<WhatIf>("/api/menu/what-if", {
        method: "POST",
        body: JSON.stringify({ ingredient_costs, selling_prices, as_of: todayISO() }),
      });
      setResult(body);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run the what-if");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="mt-4">
      <h2 className="font-display text-2xl">What if prices move?</h2>
      <p className="mt-1 text-sm text-stone-600">
        Try a chicken hike or a new board price. The rupee change uses the last 30 days of plates at today’s recipe.
      </p>
      {chicken && (
        <label className="mt-4 block text-sm">
          <span className="font-medium">Chicken ₹/kg · now average {inr(chicken.avg_unit_cost)} · trying {inr(chickenValue)}</span>
          <input
            className="mt-2 h-11 w-full accent-saffron"
            type="range"
            min={Math.max(0, Math.round(chicken.avg_unit_cost - 40))}
            max={Math.round(chicken.avg_unit_cost + 80)}
            value={chickenValue}
            onChange={(event) => {
              const next = { ...costs, [chicken.id]: event.target.value };
              setCosts(next);
            }}
          />
        </label>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {drivers
          .filter((item) => item.name !== "Chicken")
          .map((item) => (
            <Field key={item.id} label={`${item.name} ₹/${item.unit} (avg ${inr(item.avg_unit_cost)})`}>
              <input
                className={inputClass}
                inputMode="decimal"
                value={costs[item.id] ?? ""}
                placeholder={String(item.avg_unit_cost)}
                onChange={(event) => setCosts({ ...costs, [item.id]: event.target.value })}
              />
            </Field>
          ))}
        {items.map((item) => (
          <Field key={item.id} label={`${item.name} selling price`}>
            <input
              className={inputClass}
              inputMode="decimal"
              value={prices[item.id] ?? ""}
              placeholder={String(item.selling_price)}
              onChange={(event) => setPrices({ ...prices, [item.id]: event.target.value })}
            />
          </Field>
        ))}
      </div>
      <Button className="mt-3 w-full sm:w-auto" onClick={() => run()} disabled={busy}>
        {busy ? "Calculating…" : "See the effect"}
      </Button>
      <ErrorNote>{error}</ErrorNote>
      {result && (
        <div className="mt-4">
          <p className={`font-display text-3xl ${result.profit_delta >= 0 ? "text-leaf" : "text-chili"}`}>
            {result.profit_delta >= 0 ? "+" : ""}
            {inr(result.profit_delta)} over 30 days like the last ones
          </p>
          <p className="text-xs text-stone-500">{result.basis}</p>
          <ul className="mt-3 space-y-2 text-sm">
            {result.dishes.map((dish) => (
              <li key={dish.menu_item_id} className="flex flex-wrap justify-between gap-2 border-t border-line pt-2">
                <span>{dish.name}</span>
                <span>
                  Prep {inr(dish.prep_cost)} → {inr(dish.new_prep_cost)} · profit {inr(dish.profit_per_plate)} → {inr(dish.new_profit_per_plate)} · {pct(dish.new_gross_margin_pct)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
