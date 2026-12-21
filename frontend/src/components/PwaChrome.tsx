import { useEffect, useState } from "react";
import {
  installDismissed,
  isStandaloneDisplay,
  rememberInstallDismissed,
  type BeforeInstallPromptEvent,
} from "../pwa";
import { Button } from "./ui";

export function OfflineBanner() {
  const [online, setOnline] = useState(() => navigator.onLine);

  useEffect(() => {
    const goOnline = () => setOnline(true);
    const goOffline = () => setOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  if (online) return null;
  return (
    <div role="status" className="border-b border-amber-300 bg-amber-100 px-4 py-2 text-sm font-medium text-amber-950">
      You’re offline. SpiceBooks still opens, but sales and stock update only when the signal is back.
    </div>
  );
}

export function InstallPrompt() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(() => window.__spicebooksInstall ?? null);
  const [dismissed, setDismissed] = useState(() => installDismissed());
  const [standalone, setStandalone] = useState(() => isStandaloneDisplay());
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const sync = () => {
      setDeferred(window.__spicebooksInstall ?? null);
      setStandalone(isStandaloneDisplay());
    };
    sync();
    window.addEventListener("spicebooks-install-ready", sync);
    const media = window.matchMedia("(display-mode: standalone)");
    media.addEventListener("change", sync);
    return () => {
      window.removeEventListener("spicebooks-install-ready", sync);
      media.removeEventListener("change", sync);
    };
  }, []);

  if (standalone || dismissed || !deferred) return null;

  async function install() {
    if (!deferred) return;
    setBusy(true);
    try {
      await deferred.prompt();
      const choice = await deferred.userChoice;
      window.__spicebooksInstall = undefined;
      setDeferred(null);
      if (choice.outcome === "dismissed") {
        rememberInstallDismissed();
        setDismissed(true);
      }
    } finally {
      setBusy(false);
    }
  }

  function dismiss() {
    rememberInstallDismissed();
    setDismissed(true);
  }

  return (
    <div className="mx-4 mt-3 rounded-2xl border border-line bg-card p-3 shadow-card md:mx-8">
      <div className="flex items-start gap-3">
        <img src="/icons/icon-192.png" alt="" width={48} height={48} className="h-12 w-12 shrink-0 rounded-xl" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-ink">Install SpiceBooks</p>
          <p className="mt-0.5 text-sm leading-relaxed text-stone-600">
            Add it to your home screen and open today’s books with one tap.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button onClick={install} disabled={busy}>
              {busy ? "Installing…" : "Install app"}
            </Button>
            <Button tone="quiet" onClick={dismiss}>
              Not now
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
