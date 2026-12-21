import { FormEvent, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { Banner, Button, Card, ErrorNote, Field, PageHeader, inputClass } from "../components/ui";
import type { SecurityStatus } from "../types";

export default function Account() {
  const { refresh } = useAuth();
  const [status, setStatus] = useState<SecurityStatus | null>(null);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    api<SecurityStatus>("/api/auth/security")
      .then(setStatus)
      .catch((err) => setLoadError(err instanceof ApiError ? err.message : "Could not load account security"));
  }, []);

  if (loadError) return <p className="text-sm text-red-800">{loadError}</p>;
  if (!status) return <p className="py-10 text-center text-sm text-stone-500">Opening account security…</p>;

  return (
    <div className="min-w-0 space-y-4">
      <PageHeader
        eyebrow="Owner"
        title="Account & Security"
        subtitle="Change the shop password, set a Gmail recovery address, and turn on email two-factor codes."
      />
      {!status.smtp_configured && (
        <Banner>
          Gmail SMTP is not configured on this server yet. Password reset and 2FA emails cannot be sent until
          SMTP_HOST, SMTP_USER, and a Gmail App Password are set in .env.
        </Banner>
      )}
      <ChangePasswordCard />
      <RecoveryEmailCard status={status} onStatus={setStatus} onSaved={refresh} />
      <TwoFactorCard status={status} onStatus={setStatus} onSaved={refresh} />
    </div>
  );
}

function ChangePasswordCard() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setOk("");
    try {
      await api("/api/auth/password/change", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setOk("Password updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not change the password");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="font-display text-2xl text-ink">Change password</h2>
      <p className="mt-1 text-sm text-stone-600">Use at least 8 characters. You stay signed in on this phone.</p>
      <form onSubmit={onSubmit} className="mt-4 space-y-3">
        <Field label="Current password">
          <input
            className={inputClass}
            type="password"
            autoComplete="current-password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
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
        <ErrorNote>{error}</ErrorNote>
        {ok && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">{ok}</p>}
        <Button type="submit" disabled={busy} className="w-full sm:w-auto">
          {busy ? "Saving…" : "Update password"}
        </Button>
      </form>
    </Card>
  );
}

function RecoveryEmailCard({
  status,
  onStatus,
  onSaved,
}: {
  status: SecurityStatus;
  onStatus: (status: SecurityStatus) => void;
  onSaved: () => Promise<void>;
}) {
  const [email, setEmail] = useState(status.recovery_email || status.suggested_recovery_email);
  const [code, setCode] = useState("");
  const [pending, setPending] = useState(false);
  const [masked, setMasked] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);

  async function sendCode(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setOk("");
    try {
      const result = await api<{ destination_masked: string }>("/api/auth/security/recovery-email", {
        method: "POST",
        body: JSON.stringify({ recovery_email: email }),
      });
      setPending(true);
      setMasked(result.destination_masked);
      setOk(`We sent a 6-digit code to ${result.destination_masked}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send the Gmail code");
    } finally {
      setBusy(false);
    }
  }

  async function verify(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const next = await api<SecurityStatus>("/api/auth/security/recovery-email/verify", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      onStatus(next);
      setPending(false);
      setCode("");
      setOk("Gmail address verified.");
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not verify that code");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="font-display text-2xl text-ink">Recovery Gmail</h2>
      <p className="mt-1 text-sm text-stone-600">
        Password reset and 2FA codes go to this Gmail address. If your login email is already Gmail, you can keep that.
      </p>
      <p className="mt-3 text-sm">
        Current:{" "}
        <span className="font-semibold">
          {status.recovery_email_verified && status.recovery_email
            ? status.recovery_email
            : "No verified Gmail yet"}
        </span>
      </p>
      <form onSubmit={pending ? verify : sendCode} className="mt-4 space-y-3">
        <Field label="Gmail address">
          <input
            className={inputClass}
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="name@gmail.com"
            required
            disabled={pending}
          />
        </Field>
        {pending && (
          <Field label="6-digit code">
            <input
              className={`${inputClass} tracking-[0.4em]`}
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              required
            />
          </Field>
        )}
        {masked && pending && <p className="text-xs text-stone-500">Sent to {masked}. The code expires in 12 minutes.</p>}
        <ErrorNote>{error}</ErrorNote>
        {ok && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">{ok}</p>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>
            {busy ? "Please wait…" : pending ? "Verify Gmail" : "Send verification code"}
          </Button>
          {pending && (
            <Button
              type="button"
              tone="quiet"
              onClick={() => {
                setPending(false);
                setCode("");
              }}
            >
              Use a different address
            </Button>
          )}
        </div>
      </form>
    </Card>
  );
}

function TwoFactorCard({
  status,
  onStatus,
  onSaved,
}: {
  status: SecurityStatus;
  onStatus: (status: SecurityStatus) => void;
  onSaved: () => Promise<void>;
}) {
  const [setupCode, setSetupCode] = useState("");
  const [setupPending, setSetupPending] = useState(false);
  const [disablePassword, setDisablePassword] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [disableCodeSent, setDisableCodeSent] = useState(false);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);

  async function startEnable() {
    setBusy(true);
    setError("");
    setOk("");
    try {
      const result = await api<{ destination_masked: string }>("/api/auth/security/2fa/enable", { method: "POST" });
      setSetupPending(true);
      setOk(`Enter the 6-digit code sent to ${result.destination_masked}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start 2FA setup");
    } finally {
      setBusy(false);
    }
  }

  async function confirmEnable(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const next = await api<SecurityStatus>("/api/auth/security/2fa/enable/confirm", {
        method: "POST",
        body: JSON.stringify({ code: setupCode }),
      });
      onStatus(next);
      setSetupPending(false);
      setSetupCode("");
      setOk("Two-factor authentication is on.");
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not confirm 2FA");
    } finally {
      setBusy(false);
    }
  }

  async function sendDisableCode() {
    setBusy(true);
    setError("");
    try {
      const result = await api<{ destination_masked: string }>("/api/auth/security/2fa/disable/code", {
        method: "POST",
      });
      setDisableCodeSent(true);
      setOk(`Enter the 6-digit code sent to ${result.destination_masked}, or use your password.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send a disable code");
    } finally {
      setBusy(false);
    }
  }

  async function disable(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const next = await api<SecurityStatus>("/api/auth/security/2fa/disable", {
        method: "POST",
        body: JSON.stringify({
          current_password: disablePassword || null,
          code: disableCode || null,
        }),
      });
      onStatus(next);
      setDisablePassword("");
      setDisableCode("");
      setDisableCodeSent(false);
      setOk("Two-factor authentication is off.");
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not turn off 2FA");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="font-display text-2xl text-ink">Two-factor authentication</h2>
      <p className="mt-1 text-sm text-stone-600">
        After the password, SpiceBooks emails a 6-digit Gmail code. Demo shops keep this off until you turn it on.
      </p>
      <p className="mt-3 text-sm font-semibold">
        {status.two_factor_enabled
          ? `On · codes go to ${status.two_factor_destination_masked || "your Gmail"}`
          : "Off"}
      </p>
      <ErrorNote>{error}</ErrorNote>
      {ok && <p className="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">{ok}</p>}
      {!status.two_factor_enabled && !setupPending && (
        <Button className="mt-4 w-full sm:w-auto" onClick={startEnable} disabled={busy}>
          {busy ? "Sending…" : "Turn on Gmail 2FA"}
        </Button>
      )}
      {!status.two_factor_enabled && setupPending && (
        <form onSubmit={confirmEnable} className="mt-4 space-y-3">
          <Field label="Setup code">
            <input
              className={`${inputClass} tracking-[0.4em]`}
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              value={setupCode}
              onChange={(e) => setSetupCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              required
            />
          </Field>
          <Button type="submit" disabled={busy} className="w-full sm:w-auto">
            {busy ? "Checking…" : "Confirm and turn on 2FA"}
          </Button>
        </form>
      )}
      {status.two_factor_enabled && (
        <form onSubmit={disable} className="mt-4 space-y-3">
          <Field label="Current password">
            <input
              className={inputClass}
              type="password"
              autoComplete="current-password"
              value={disablePassword}
              onChange={(e) => setDisablePassword(e.target.value)}
            />
          </Field>
          {disableCodeSent && (
            <Field label="Or 6-digit code">
              <input
                className={`${inputClass} tracking-[0.4em]`}
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength={6}
                value={disableCode}
                onChange={(e) => setDisableCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              />
            </Field>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" tone="ink" disabled={busy}>
              {busy ? "Please wait…" : "Turn off 2FA"}
            </Button>
            <Button type="button" tone="quiet" onClick={sendDisableCode} disabled={busy}>
              Email a 2FA code
            </Button>
          </div>
        </form>
      )}
    </Card>
  );
}
