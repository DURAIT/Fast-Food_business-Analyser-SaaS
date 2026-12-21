import { useState } from "react";
import { api } from "../api";
import { Banner, Button, Card, PageHeader, Spinner } from "../components/ui";
import { copyText, inr } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import type { GrowthKit, Recommendation } from "../types";

const STATUS = [
  { id: "todo", label: "To do" },
  { id: "in_progress", label: "Doing" },
  { id: "done", label: "Done" },
] as const;

export default function Advisor() {
  const recs = useLoad<{ recommendations: Recommendation[] }>("/api/advisor/recommendations");
  const kit = useLoad<GrowthKit>("/api/growth/kit");
  const [busy, setBusy] = useState(false);

  async function setStatus(id: number, status: string) {
    await api(`/api/advisor/recommendations/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
    recs.reload();
  }

  async function refresh() {
    setBusy(true);
    await api("/api/advisor/refresh", { method: "POST" });
    recs.reload();
    setBusy(false);
  }

  if (recs.loading || kit.loading) return <Spinner />;
  const rows = recs.data?.recommendations || [];

  return (
    <div className="min-w-0">
      <PageHeader
        eyebrow="Advisor"
        title="What to do next"
        subtitle="Rules run on your own margins, bills, plates, and the competitors saved for this shop. Rupee figures are 30-day estimates with the assumption written in the note. No API key is required."
        action={
          <Button tone="quiet" onClick={refresh} disabled={busy}>
            {busy ? "Refreshing…" : "Refresh from today’s books"}
          </Button>
        }
      />
      {kit.data?.notice && <Banner>{kit.data.notice}</Banner>}
      <div className="space-y-3">
        {rows.map((row) => (
          <Card key={row.id} className={row.status === "done" ? "opacity-70" : ""}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                  {labelFor(row.category)}
                  {row.source === "openai" ? " · model note" : ""}
                </p>
                <h2 className="font-display text-2xl">{row.title}</h2>
              </div>
              <div className="text-right">
                <p className="font-display text-2xl text-leaf">{inr(row.impact_inr)}</p>
                <p className="text-xs text-stone-500">{row.impact_label}</p>
              </div>
            </div>
            <p className="mt-2 text-sm leading-relaxed text-stone-700">{row.body}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {STATUS.map((status) => (
                <button
                  key={status.id}
                  onClick={() => setStatus(row.id, status.id)}
                  className={`min-h-11 rounded-full px-4 text-sm font-semibold ${row.status === status.id ? "bg-ink text-white" : "bg-stone-100 text-stone-600"}`}
                >
                  {status.label}
                </button>
              ))}
            </div>
          </Card>
        ))}
        {rows.length === 0 && <p className="text-sm text-stone-500">Add a few sales and the advisor will have something to say.</p>}
      </div>
      {kit.data && <Growth kit={kit.data} />}
    </div>
  );
}

function Growth({ kit }: { kit: GrowthKit }) {
  return (
    <div className="mt-6">
      <h2 className="break-words font-display text-3xl">WhatsApp growth kit</h2>
      <p className="mt-1 max-w-2xl text-sm text-stone-600">
        {kit.review_count ?? 0} Google reviews
        {kit.competitor_review_counts.length ? ` against ${kit.competitor_review_counts.slice(0, 3).join(", ")} at nearby shops` : ""}.
        The order link, the menu broadcast, and the review request are ready to paste.
      </p>
      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        <CopyCard title="Click-to-chat order link" text={kit.order_link || kit.order_text} href={kit.order_link} />
        <CopyCard title="Menu broadcast" text={kit.broadcast_text} />
        <CopyCard title="Ask for a Google review" text={kit.review_text} href={kit.maps_url} />
      </div>
    </div>
  );
}

function CopyCard({ title, text, href }: { title: string; text: string; href?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Card>
      <h3 className="font-semibold">{title}</h3>
      <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap text-xs leading-relaxed text-stone-600">{text}</pre>
      <div className="mt-3 flex gap-2">
        <Button
          tone="quiet"
          onClick={async () => {
            const ok = await copyText(text);
            setCopied(ok);
          }}
        >
          {copied ? "Copied" : "Copy"}
        </Button>
        {href && (
          <a href={href} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center text-sm font-semibold text-chili">
            Open
          </a>
        )}
      </div>
    </Card>
  );
}

function labelFor(category: string): string {
  const labels: Record<string, string> = {
    food_cost: "Food cost",
    reviews: "Reviews",
    menu_gap: "Menu gap",
    combo: "Combo",
    hours: "Hours",
    whatsapp: "WhatsApp",
    operations: "Operations",
    advisor: "Extra note",
  };
  return labels[category] || category;
}
