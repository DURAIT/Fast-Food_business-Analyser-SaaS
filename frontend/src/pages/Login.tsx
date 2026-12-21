import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { ApiError } from "../api";
import { useAuth } from "../auth";
import { InstallPrompt, OfflineBanner } from "../components/PwaChrome";
import { Button, ErrorNote, Field, inputClass } from "../components/ui";

const DEMOS = [
  {
    shop: "Salt & pepper fastfood",
    note: "Verified Salem listing. Sales and prices are sample books.",
    email: "owner@saltandpepper.example",
    password: "SaltPepper123",
  },
  {
    shop: "Coastal Bites",
    note: "Second sample tenant. Use it to see that shops stay separate.",
    email: "owner@coastalbites.example",
    password: "CoastalBites123",
  },
];

export default function Login() {
  const { user, login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState(DEMOS[0].email);
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [shopName, setShopName] = useState("");
  const [city, setCity] = useState("");
  const [whatsapp, setWhatsapp] = useState("");
  const [starter, setStarter] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "login") await login(email, password);
      else {
        await register({
          email,
          password,
          full_name: fullName,
          shop_name: shopName,
          city,
          whatsapp_number: whatsapp,
          starter_menu: starter,
        });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not sign in");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="relative hidden overflow-hidden bg-ink px-12 py-14 text-stone-100 lg:block">
        <div className="absolute -left-16 top-10 h-56 w-56 rounded-full bg-saffron/30 blur-3xl" />
        <p className="relative font-display text-5xl leading-tight text-white">
          Know today’s plates, prep cost, and what to cook next.
        </p>
        <p className="relative mt-6 max-w-md text-stone-300">
          SpiceBooks is the daily ledger for a small fast-food counter. Turnover, raw-material bills, plate cost,
          Salem competitors, and a WhatsApp summary — on the phone you already have in your apron pocket.
        </p>
        <dl className="relative mt-10 grid max-w-md grid-cols-2 gap-4 text-sm">
          <div className="rounded-2xl bg-white/5 p-4">
            <dt className="text-stone-400">Flagship demo</dt>
            <dd className="mt-1 font-semibold text-white">Salt & pepper fastfood, I Agraharam</dd>
          </div>
          <div className="rounded-2xl bg-white/5 p-4">
            <dt className="text-stone-400">The growth gap</dt>
            <dd className="mt-1 font-semibold text-white">4.5★ from only 4 Google reviews</dd>
          </div>
        </dl>
      </section>
      <section className="flex flex-col px-0 py-0">
        <OfflineBanner />
        <InstallPrompt />
        <div className="flex flex-1 items-center justify-center px-4 py-10" style={{ paddingTop: "max(2.5rem, env(safe-area-inset-top))", paddingBottom: "max(2.5rem, env(safe-area-inset-bottom))" }}>
        <div className="w-full max-w-md">
          <p className="font-display text-4xl text-ink">SpiceBooks</p>
          <p className="mt-1 text-sm text-stone-600">Daily books for your fast-food shop. Amounts in ₹.</p>
          <div className="mt-6 grid grid-cols-2 rounded-xl bg-white p-1 text-sm font-semibold">
            <button
              className={`min-h-11 rounded-lg py-2 ${mode === "login" ? "bg-ink text-white" : "text-stone-500"}`}
              onClick={() => setMode("login")}
            >
              Sign in
            </button>
            <button
              className={`min-h-11 rounded-lg py-2 ${mode === "register" ? "bg-ink text-white" : "text-stone-500"}`}
              onClick={() => setMode("register")}
            >
              New shop
            </button>
          </div>
          <form onSubmit={onSubmit} className="mt-4 space-y-3">
            {mode === "register" && (
              <>
                <Field label="Your name">
                  <input className={inputClass} value={fullName} onChange={(e) => setFullName(e.target.value)} required />
                </Field>
                <Field label="Shop name">
                  <input className={inputClass} value={shopName} onChange={(e) => setShopName(e.target.value)} required />
                </Field>
                <Field label="City">
                  <input className={inputClass} value={city} onChange={(e) => setCity(e.target.value)} placeholder="Salem" />
                </Field>
                <Field label="WhatsApp number">
                  <input className={inputClass} value={whatsapp} onChange={(e) => setWhatsapp(e.target.value)} placeholder="+91" />
                </Field>
              </>
            )}
            <Field label="Email">
              <input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </Field>
            <Field label="Password">
              <input
                className={inputClass}
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
              />
            </Field>
            {mode === "register" && (
              <label className="flex min-h-11 items-start gap-2 text-sm text-stone-600">
                <input type="checkbox" checked={starter} onChange={(e) => setStarter(e.target.checked)} className="mt-1 h-5 w-5" />
                Start with Chicken Fried Rice, Egg Fried Rice, and Chicken-65. Prices are samples until you edit them.
              </label>
            )}
            <ErrorNote>{error}</ErrorNote>
            <Button type="submit" className="w-full" disabled={busy}>
              {busy ? "Please wait…" : mode === "login" ? "Open today’s books" : "Create my shop"}
            </Button>
          </form>
          {mode === "login" && (
            <div className="mt-6 space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Demo shops</p>
              {DEMOS.map((demo) => (
                <button
                  key={demo.email}
                  className="w-full rounded-2xl border border-line bg-card px-4 py-3 text-left"
                  onClick={() => {
                    setEmail(demo.email);
                    setPassword(demo.password);
                  }}
                >
                  <span className="block text-sm font-semibold">{demo.shop}</span>
                  <span className="block text-xs text-stone-500">{demo.note}</span>
                  <span className="mt-1 block text-xs text-stone-400">
                    {demo.email} · {demo.password}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
        </div>
      </section>
    </div>
  );
}
