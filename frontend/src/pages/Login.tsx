import { FormEvent, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { InstallPrompt, OfflineBanner } from "../components/PwaChrome";
import { Button, ErrorNote, Field, inputClass } from "../components/ui";
import type { TwoFactorChallenge } from "../types";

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

type Mode = "login" | "register" | "forgot" | "reset" | "twofactor";

export default function Login() {
  const { user, login, register, completeTwoFactor } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState(DEMOS[0].email);
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [shopName, setShopName] = useState("");
  const [city, setCity] = useState("");
  const [whatsapp, setWhatsapp] = useState("");
  const [starter, setStarter] = useState(true);
  const [resetCode, setResetCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [challenge, setChallenge] = useState<TwoFactorChallenge | null>(null);
  const [otp, setOtp] = useState("");
  const [resendWait, setResendWait] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (resendWait <= 0) return;
    const timer = window.setTimeout(() => setResendWait((value) => value - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendWait]);

  if (user) return <Navigate to="/" replace />;

  function resetMessages() {
    setError("");
    setNotice("");
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    resetMessages();
    try {
      if (mode === "login") {
        const pending = await login(email, password);
        if (pending) {
          setChallenge(pending);
          setOtp("");
          setResendWait(pending.resend_after_seconds);
          setMode("twofactor");
          setNotice(`Enter the 6-digit code sent to ${pending.destination_masked}.`);
        }
      } else if (mode === "register") {
        await register({
          email,
          password,
          full_name: fullName,
          shop_name: shopName,
          city,
          whatsapp_number: whatsapp,
          starter_menu: starter,
        });
      } else if (mode === "forgot") {
        const result = await api<{ message: string }>("/api/auth/password/forgot", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setNotice(result.message);
        setMode("reset");
      } else if (mode === "reset") {
        await api("/api/auth/password/reset", {
          method: "POST",
          body: JSON.stringify({
            email,
            code: resetCode,
            new_password: newPassword,
            confirm_password: confirmPassword,
          }),
        });
        setPassword("");
        setResetCode("");
        setNewPassword("");
        setConfirmPassword("");
        setMode("login");
        setNotice("Password updated. Sign in with the new password.");
      } else if (mode === "twofactor" && challenge) {
        await completeTwoFactor(challenge.challenge_token, otp);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not sign in");
    } finally {
      setBusy(false);
    }
  }

  async function resendTwoFactor() {
    if (!challenge || resendWait > 0) return;
    setBusy(true);
    resetMessages();
    try {
      const next = await api<TwoFactorChallenge>("/api/auth/login/2fa/resend", {
        method: "POST",
        body: JSON.stringify({ challenge_token: challenge.challenge_token }),
      });
      setChallenge(next);
      setOtp("");
      setResendWait(next.resend_after_seconds);
      setNotice(`A new code was sent to ${next.destination_masked}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not resend the code");
    } finally {
      setBusy(false);
    }
  }

  const heading =
    mode === "forgot" || mode === "reset"
      ? "Reset password"
      : mode === "twofactor"
        ? "Check your Gmail"
        : "SpiceBooks";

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
      <section className="flex min-w-0 flex-col px-0 py-0">
        <OfflineBanner />
        <InstallPrompt />
        <div
          className="flex flex-1 items-center justify-center px-4 py-10"
          style={{ paddingTop: "max(2.5rem, env(safe-area-inset-top))", paddingBottom: "max(2.5rem, env(safe-area-inset-bottom))" }}
        >
          <div className="w-full max-w-md min-w-0">
            <p className="font-display text-4xl text-ink">{heading}</p>
            <p className="mt-1 text-sm text-stone-600">Daily books for your fast-food shop. Amounts in ₹.</p>
            {(mode === "login" || mode === "register") && (
              <div className="mt-6 grid grid-cols-2 rounded-xl bg-white p-1 text-sm font-semibold">
                <button
                  type="button"
                  className={`min-h-11 rounded-lg py-2 ${mode === "login" ? "bg-ink text-white" : "text-stone-500"}`}
                  onClick={() => {
                    setMode("login");
                    resetMessages();
                  }}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  className={`min-h-11 rounded-lg py-2 ${mode === "register" ? "bg-ink text-white" : "text-stone-500"}`}
                  onClick={() => {
                    setMode("register");
                    resetMessages();
                  }}
                >
                  New shop
                </button>
              </div>
            )}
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
              {(mode === "login" || mode === "register" || mode === "forgot" || mode === "reset") && (
                <Field label="Email">
                  <input
                    className={inputClass}
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    disabled={mode === "reset"}
                  />
                </Field>
              )}
              {(mode === "login" || mode === "register") && (
                <Field label="Password">
                  <input
                    className={inputClass}
                    type="password"
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={8}
                  />
                </Field>
              )}
              {mode === "login" && (
                <div className="flex justify-end">
                  <button
                    type="button"
                    className="inline-flex min-h-11 items-center text-sm font-semibold text-chili"
                    onClick={() => {
                      setMode("forgot");
                      resetMessages();
                    }}
                  >
                    Forgot password?
                  </button>
                </div>
              )}
              {mode === "forgot" && (
                <p className="text-sm text-stone-600">
                  Enter the shop email. If an account exists, we send a 6-digit code to the recovery Gmail or the account email.
                </p>
              )}
              {mode === "reset" && (
                <>
                  <Field label="6-digit code">
                    <input
                      className={`${inputClass} tracking-[0.4em]`}
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      pattern="[0-9]{6}"
                      maxLength={6}
                      value={resetCode}
                      onChange={(e) => setResetCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      required
                    />
                  </Field>
                  <Field label="New password">
                    <input
                      className={inputClass}
                      type="password"
                      autoComplete="new-password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      required
                      minLength={8}
                    />
                  </Field>
                  <Field label="Confirm new password">
                    <input
                      className={inputClass}
                      type="password"
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      required
                      minLength={8}
                    />
                  </Field>
                </>
              )}
              {mode === "twofactor" && (
                <>
                  <p className="text-sm text-stone-600">
                    Two-factor authentication is on for this shop. Enter the code from Gmail to open today’s books.
                  </p>
                  <Field label="6-digit verification code">
                    <input
                      className={`${inputClass} tracking-[0.4em]`}
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      pattern="[0-9]{6}"
                      maxLength={6}
                      value={otp}
                      onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      required
                    />
                  </Field>
                </>
              )}
              {mode === "register" && (
                <label className="flex min-h-11 items-start gap-2 text-sm text-stone-600">
                  <input type="checkbox" checked={starter} onChange={(e) => setStarter(e.target.checked)} className="mt-1 h-5 w-5" />
                  Start with Chicken Fried Rice, Egg Fried Rice, and Chicken-65. Prices are samples until you edit them.
                </label>
              )}
              {notice && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">{notice}</p>}
              <ErrorNote>{error}</ErrorNote>
              <Button type="submit" className="w-full" disabled={busy}>
                {busy
                  ? "Please wait…"
                  : mode === "login"
                    ? "Open today’s books"
                    : mode === "register"
                      ? "Create my shop"
                      : mode === "forgot"
                        ? "Send reset code"
                        : mode === "reset"
                          ? "Save new password"
                          : "Verify and open books"}
              </Button>
            </form>
            {mode === "twofactor" && (
              <div className="mt-3 flex flex-col gap-2">
                <Button type="button" tone="quiet" className="w-full" onClick={resendTwoFactor} disabled={busy || resendWait > 0}>
                  {resendWait > 0 ? `Resend code in ${resendWait}s` : "Resend code"}
                </Button>
                <Button
                  type="button"
                  tone="quiet"
                  className="w-full"
                  onClick={() => {
                    setMode("login");
                    setChallenge(null);
                    setOtp("");
                    resetMessages();
                  }}
                >
                  Back to sign in
                </Button>
              </div>
            )}
            {(mode === "forgot" || mode === "reset") && (
              <Button
                type="button"
                tone="quiet"
                className="mt-3 w-full"
                onClick={() => {
                  setMode("login");
                  resetMessages();
                }}
              >
                Back to sign in
              </Button>
            )}
            {mode === "login" && (
              <div className="mt-6 space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Demo shops</p>
                {DEMOS.map((demo) => (
                  <button
                    key={demo.email}
                    type="button"
                    className="w-full rounded-2xl border border-line bg-card px-4 py-3 text-left"
                    onClick={() => {
                      setEmail(demo.email);
                      setPassword(demo.password);
                    }}
                  >
                    <span className="block text-sm font-semibold">{demo.shop}</span>
                    <span className="block text-xs text-stone-500">{demo.note}</span>
                    <span className="mt-1 block break-all text-xs text-stone-400">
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
