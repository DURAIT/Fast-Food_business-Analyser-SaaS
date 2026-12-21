import { Link } from "react-router-dom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Bar,
  BarChart,
} from "recharts";
import { Banner, Card, Kpi, PageHeader, Spinner } from "../components/ui";
import { formatDay, inr, pct, qty } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { Dashboard as DashboardData } from "../types";

const saffron = "#e07a2f";
const chili = "#9a3412";
const leaf = "#0f766e";

function compactAxis(value: number): string {
  const amount = Number(value);
  if (Math.abs(amount) >= 1000) {
    const thousands = amount / 1000;
    const digits = Math.abs(thousands) >= 10 ? 0 : 1;
    return `${thousands.toFixed(digits)}k`;
  }
  return String(Math.round(amount));
}

export default function Dashboard() {
  const { data, error, loading } = useLoad<DashboardData>("/api/dashboard");
  if (loading) return <Spinner />;
  if (error || !data) return <p className="text-sm text-red-800">{error || "No books yet"}</p>;
  const { kpis } = data;
  const profitTone = kpis.net_profit >= 0 ? "good" : "bad";
  return (
    <div className="min-w-0">
      {data.notice && <Banner>{data.notice}</Banner>}
      <PageHeader
        eyebrow={formatDay(data.as_of)}
        title={data.shop.name}
        subtitle={[data.shop.locality, data.shop.city, data.shop.pincode].filter(Boolean).join(" · ")}
        action={
          <div className="text-right text-sm">
            <p className="font-semibold text-ink">
              {data.shop.google_rating ?? "—"}★ · {data.shop.google_review_count ?? 0} Google reviews
            </p>
            <Link to="/advisor" className="inline-flex min-h-11 items-center text-xs font-semibold text-chili">
              Review gap is the growth job →
            </Link>
          </div>
        }
      />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi label="Today’s turnover" value={inr(kpis.turnover)} hint={`Yesterday ${inr(kpis.yesterday_turnover)}`} />
        <Kpi
          label="Raw material spend"
          value={inr(kpis.raw_material_spend)}
          hint="Bills dated today. This is stock, not deducted again."
          tone="warn"
        />
        <Kpi label="Food prep cost" value={inr(kpis.prep_cost)} hint="Cost of the plates you actually sold" />
        <Kpi
          label="Net profit"
          value={inr(kpis.net_profit)}
          hint={`${pct(kpis.net_margin_pct)} after prep, staff, rent share, power, and misc. Yesterday ${inr(kpis.yesterday_net_profit)}`}
          tone={profitTone}
        />
        <Kpi
          label={`${kpis.month_label} turnover`}
          value={inr(kpis.mtd_turnover)}
          hint={`${kpis.days_elapsed} of ${kpis.days_in_month} days · net ${inr(kpis.mtd_net_profit)}`}
        />
        <Kpi
          label="Month-end projection"
          value={inr(kpis.month_end_projection)}
          hint={`If the rest of the month matches this pace. Net about ${inr(kpis.month_end_net_projection)}.`}
        />
        <Kpi
          label="Top dish today"
          value={kpis.top_dish?.name ?? "No plates yet"}
          hint={kpis.top_dish ? `${kpis.top_dish.plates} plates · ${inr(kpis.top_dish.turnover)}` : "Enter sales when the sitting ends"}
        />
        <Kpi
          label="Plates today"
          value={String(kpis.plates)}
          hint={`Dine-in ${kpis.channels.dine_in ?? 0} · Parcel ${kpis.channels.parcel ?? 0} · WhatsApp ${kpis.channels.whatsapp ?? 0}`}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.4fr_0.8fr]">
        <Card>
          <h2 className="font-display text-xl">Last 30 days</h2>
          <p className="mb-3 text-xs text-stone-500">Turnover, food prep cost, and net profit. Prep cost is plates sold, not the purchase bills.</p>
          <div className="h-72 w-full min-w-0 overflow-hidden">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.series} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#eadfce" vertical={false} />
                <XAxis dataKey="date" tickFormatter={(value) => String(value).slice(5)} tick={{ fontSize: 11 }} minTickGap={16} />
                <YAxis tick={{ fontSize: 11 }} width={36} tickFormatter={compactAxis} />
                <Tooltip formatter={(value, name) => [inr(Number(value)), String(name)]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="turnover" name="Turnover" stroke={saffron} strokeWidth={2.4} dot={false} />
                <Line type="monotone" dataKey="prep_cost" name="Prep cost" stroke={chili} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="net_profit" name="Net profit" stroke={leaf} strokeWidth={2.4} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-xl">WhatsApp daily summary</h2>
          <p className="mt-1 text-xs text-stone-500">Opens a chat to this shop’s WhatsApp Business number with today’s numbers filled in.</p>
          <pre className="mt-3 max-h-48 overflow-auto whitespace-pre-wrap rounded-xl bg-stone-50 p-3 text-xs leading-relaxed text-stone-700">
            {data.whatsapp.text}
          </pre>
          {data.whatsapp.url ? (
            <a
              href={data.whatsapp.url}
              target="_blank"
              rel="noreferrer"
              className="mt-3 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-[#128C7E] px-4 text-sm font-semibold text-white"
            >
              Send today’s summary on WhatsApp
            </a>
          ) : (
            <p className="mt-3 text-sm text-stone-500">Add a WhatsApp number in Area to enable the button.</p>
          )}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-display text-xl">Monthly turnover</h2>
          <p className="mb-3 text-xs text-stone-500">Months that have books. The sample shop carries 30 days, so you will see the months those days fall in.</p>
          <div className="h-56 w-full min-w-0 overflow-hidden">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#eadfce" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} width={36} tickFormatter={compactAxis} />
                <Tooltip formatter={(value, name) => [inr(Number(value)), String(name)]} />
                <Bar dataKey="turnover" name="Turnover" fill={saffron} radius={[8, 8, 0, 0]} />
                <Bar dataKey="net_profit" name="Net profit" fill={leaf} radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-xl">Dish profit, last 30 days</h2>
          <p className="mb-3 text-xs text-stone-500">Gross profit after prep cost, before staff and rent. Margin is on the right.</p>
          <div className="h-64 w-full min-w-0 overflow-hidden">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.dishes} layout="vertical" margin={{ top: 4, right: 8, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="#eadfce" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={compactAxis} />
                <YAxis type="category" dataKey="name" width={108} tick={{ fontSize: 10 }} />
                <Tooltip formatter={(value, name) => [inr(Number(value)), String(name)]} />
                <Bar dataKey="profit" name="Profit" fill={leaf} radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <ul className="mt-2 space-y-1 text-sm">
            {data.dishes.map((dish) => (
              <li key={dish.menu_item_id} className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
                <span className="min-w-0">{dish.name}</span>
                <span className="text-stone-500">
                  {pct(dish.margin_pct)} · {inr(dish.profit_per_plate)} / plate
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-xl">Low stock</h2>
          <Link to="/materials" className="inline-flex min-h-11 items-center text-sm font-semibold text-chili">
            Open the purchase ledger
          </Link>
        </div>
        {data.low_stock.length === 0 ? (
          <p className="mt-2 text-sm text-stone-500">Nothing is under its reorder line.</p>
        ) : (
          <ul className="mt-3 flex flex-wrap gap-2">
            {data.low_stock.map((item) => (
              <li key={item.id} className="rounded-full bg-amber-100 px-3 py-1 text-sm text-amber-950">
                {item.name}: {qty(item.current_stock, item.unit)} · reorder {qty(item.reorder_level, item.unit)}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-4 text-xs leading-relaxed text-stone-500">
          Net profit = turnover − food prep cost of plates sold − staff, rent share, electricity, and misc. Raw-material
          purchases fill the store room. They are not subtracted a second time. These are management books, not a GST return.
        </p>
      </Card>
    </div>
  );
}
