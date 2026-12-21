import { useEffect, useMemo, useState } from "react";
import { ApiError, api } from "../api";
import { Banner, Button, Card, ErrorNote, PageHeader, Spinner } from "../components/ui";
import { formatDay, inr, monthParts, pct, shiftISO, todayISO } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { DayBook, MenuItem, MonthLedger } from "../types";
import { CHANNELS, EXPENSES } from "../types";

type PlateMap = Record<number, Record<string, number>>;

export default function Sales() {
  const [date, setDate] = useState(todayISO());
  const menu = useLoad<{ items: MenuItem[] }>("/api/menu");
  const day = useLoad<DayBook>(`/api/sales/days?sale_date=${date}`);
  const parts = monthParts(date);
  const month = useLoad<MonthLedger>(`/api/sales/month?year=${parts.year}&month=${parts.month}&as_of=${todayISO()}`);
  const [plates, setPlates] = useState<PlateMap>({});
  const [expenses, setExpenses] = useState<Record<string, number>>({ staff: 0, rent: 0, electricity: 0, misc: 0 });
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState("");

  useEffect(() => {
    if (!day.data || !menu.data) return;
    const next: PlateMap = {};
    for (const item of menu.data.items.filter((row) => row.is_active)) {
      next[item.id] = { dine_in: 0, parcel: 0, whatsapp: 0 };
    }
    for (const line of day.data.lines) {
      next[line.menu_item_id] = next[line.menu_item_id] || { dine_in: 0, parcel: 0, whatsapp: 0 };
      next[line.menu_item_id][line.channel] = line.plates;
    }
    setPlates(next);
    const expenseSeed: Record<string, number> = { staff: 0, rent: 0, electricity: 0, misc: 0 };
    const source = day.data.expenses.length ? day.data.expenses : day.data.suggested_expenses;
    for (const row of source) expenseSeed[row.category] = row.amount;
    setExpenses(expenseSeed);
    setNote(day.data.expenses.length ? "" : day.data.suggestion_note);
    setSaved("");
  }, [day.data, menu.data]);

  const active = (menu.data?.items || []).filter((item) => item.is_active);
  const preview = useMemo(() => {
    let turnover = 0;
    let prep = 0;
    let count = 0;
    for (const item of active) {
      const row = plates[item.id] || {};
      const total = CHANNELS.reduce((sum, channel) => sum + (row[channel.id] || 0), 0);
      turnover += total * item.selling_price;
      prep += total * item.prep_cost;
      count += total;
    }
    const opex = EXPENSES.reduce((sum, expense) => sum + (expenses[expense.id] || 0), 0);
    const net = turnover - prep - opex;
    return { turnover, prep, opex, net, count, margin: turnover ? (net / turnover) * 100 : 0 };
  }, [active, plates, expenses]);

  function setPlate(id: number, channel: string, value: number) {
    setPlates((current) => ({
      ...current,
      [id]: { ...current[id], [channel]: Math.max(0, value) },
    }));
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      const lines = active.flatMap((item) =>
        CHANNELS.map((channel) => ({
          menu_item_id: item.id,
          channel: channel.id,
          plates: plates[item.id]?.[channel.id] || 0,
        })),
      );
      await api("/api/sales/days", {
        method: "PUT",
        body: JSON.stringify({
          sale_date: date,
          lines,
          expenses: EXPENSES.map((expense) => ({ category: expense.id, amount: expenses[expense.id] || 0 })),
        }),
      });
      setSaved("Saved. Prep cost uses today’s average ingredient prices.");
      day.reload();
      month.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  async function copyYesterday() {
    const previous = await api<DayBook>(`/api/sales/days?sale_date=${shiftISO(date, -1)}`);
    setPlates((current) => {
      const next = { ...current };
      for (const line of previous.lines) {
        next[line.menu_item_id] = { ...(next[line.menu_item_id] || { dine_in: 0, parcel: 0, whatsapp: 0 }) };
        next[line.menu_item_id][line.channel] = line.plates;
      }
      return next;
    });
    if (previous.expenses.length) {
      const expenseSeed: Record<string, number> = { staff: 0, rent: 0, electricity: 0, misc: 0 };
      for (const row of previous.expenses) expenseSeed[row.category] = row.amount;
      setExpenses(expenseSeed);
    }
    setNote("Started from yesterday. Change anything that was different, then save.");
  }

  async function downloadCsv() {
    const start = `${parts.year}-${String(parts.month).padStart(2, "0")}-01`;
    const text = await api<string>(`/api/sales/export?view=summary&start=${start}&end=${date}`);
    const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `spicebooks-${start}-to-${date}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  if (menu.loading || day.loading) return <Spinner />;

  return (
    <div className="min-w-0">
      <PageHeader
        eyebrow="Counter"
        title="Daily sales"
        subtitle="Plates by dish and channel. Saving recalculates prep cost from your current average purchase prices and updates stock."
        action={
          <div className="flex flex-wrap gap-2">
            <Button tone="quiet" onClick={copyYesterday}>
              Start from yesterday
            </Button>
            <Button tone="quiet" onClick={downloadCsv}>
              CSV
            </Button>
          </div>
        }
      />
      <div className="mb-4 grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
        <Button tone="quiet" onClick={() => setDate(shiftISO(date, -1))}>
          Previous
        </Button>
        <Button tone="quiet" onClick={() => setDate(shiftISO(date, 1))}>
          Next
        </Button>
        <input
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
          className="col-span-2 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-base sm:w-auto"
        />
        <Button tone="ink" onClick={() => setDate(todayISO())}>
          Today
        </Button>
        <span className="col-span-2 text-sm text-stone-500 sm:col-auto">{formatDay(date)}</span>
      </div>
      {note && <Banner>{note}</Banner>}
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Mini label="Turnover" value={inr(preview.turnover)} />
        <Mini label="Prep cost" value={inr(preview.prep)} />
        <Mini label="Operating" value={inr(preview.opex)} />
        <Mini label="Net" value={inr(preview.net)} hint={pct(preview.margin)} />
      </div>
      <div className="space-y-3">
        {active.map((item) => (
          <Card key={item.id}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="font-display text-2xl">{item.name}</h2>
              <p className="text-sm text-stone-500">
                {inr(item.selling_price)} · prep {inr(item.prep_cost)} · profit {inr(item.profit_per_plate)}
                {item.is_sample_price ? " · sample price" : ""}
              </p>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              {CHANNELS.map((channel) => (
                <div key={channel.id} className="rounded-xl bg-stone-50 p-2">
                  <p className="px-1 text-xs font-semibold uppercase tracking-wide text-stone-500">{channel.label}</p>
                  <div className="mt-1 flex items-center gap-2">
                    <button
                      className="h-12 w-12 shrink-0 touch-manipulation rounded-xl bg-white text-xl font-semibold"
                      aria-label={`Remove one ${channel.label} plate of ${item.name}`}
                      onClick={() => setPlate(item.id, channel.id, (plates[item.id]?.[channel.id] || 0) - 1)}
                    >
                      −
                    </button>
                    <input
                      inputMode="numeric"
                      className="h-12 w-full min-w-0 rounded-xl border border-line text-center text-lg font-semibold"
                      value={plates[item.id]?.[channel.id] ?? 0}
                      onChange={(event) => setPlate(item.id, channel.id, Number(event.target.value || 0))}
                    />
                    <button
                      className="h-12 w-12 shrink-0 touch-manipulation rounded-xl bg-saffron text-xl font-semibold text-white"
                      aria-label={`Add one ${channel.label} plate of ${item.name}`}
                      onClick={() => setPlate(item.id, channel.id, (plates[item.id]?.[channel.id] || 0) + 1)}
                    >
                      +
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>
      <Card className="mt-4">
        <h2 className="font-display text-xl">Operating expenses for the day</h2>
        <p className="mb-3 text-xs text-stone-500">Rent share is monthly rent divided by the days you open. It is not the whole month on one day.</p>
        <div className="grid gap-3 sm:grid-cols-4">
          {EXPENSES.map((expense) => (
            <label key={expense.id} className="text-sm">
              <span className="mb-1 block text-stone-500">{expense.label}</span>
              <input
                inputMode="decimal"
                className="min-h-11 w-full rounded-xl border border-line px-3 text-base"
                value={expenses[expense.id] ?? 0}
                onChange={(event) => setExpenses({ ...expenses, [expense.id]: Number(event.target.value || 0) })}
              />
            </label>
          ))}
        </div>
      </Card>
      <div className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-white/95 p-3 md:sticky md:bottom-4 md:z-10 md:backdrop-blur">
        <Button onClick={save} disabled={busy} className="min-w-0 flex-1">
          {busy ? "Saving…" : `Save ${formatDay(date)} · ${preview.count} plates`}
        </Button>
        {saved && <p className="text-sm text-leaf">{saved}</p>}
        <ErrorNote>{error || day.error || menu.error}</ErrorNote>
      </div>
      {month.data && (
        <Card className="mt-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h2 className="font-display text-xl">{month.data.label}</h2>
            <p className="text-sm text-stone-600">
              Turnover {inr(month.data.turnover)} · net {inr(month.data.net_profit)} · pace {inr(month.data.projection_turnover)}
            </p>
          </div>
          <div className="mt-3 max-h-72 max-w-full overflow-auto">
            <table className="w-full min-w-[18rem] text-left text-sm">
              <thead className="text-xs uppercase text-stone-500">
                <tr>
                  <th className="py-2">Day</th>
                  <th>Turnover</th>
                  <th>Prep</th>
                  <th>Net</th>
                </tr>
              </thead>
              <tbody>
                {month.data.days
                  .filter((row) => row.turnover || row.operating_expenses || row.date === date)
                  .map((row) => (
                    <tr key={row.date} className="border-t border-line">
                      <td className="py-1">
                        <button className="inline-flex min-h-11 items-center font-medium" onClick={() => setDate(row.date)}>
                          {formatDay(row.date)}
                        </button>
                      </td>
                      <td className="whitespace-nowrap">{inr(row.turnover)}</td>
                      <td className="whitespace-nowrap">{inr(row.prep_cost)}</td>
                      <td className="whitespace-nowrap">{inr(row.net_profit)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

function Mini({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="min-w-0 rounded-2xl border border-line bg-card px-3 py-2">
      <p className="text-xs uppercase tracking-wide text-stone-500">{label}</p>
      <p className="break-words font-display text-lg leading-tight sm:text-xl">{value}</p>
      {hint && <p className="text-xs text-stone-500">{hint}</p>}
    </div>
  );
}
