export type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
};

declare global {
  interface Window {
    __spicebooksInstall?: BeforeInstallPromptEvent;
  }
}

const DISMISS_KEY = "spicebooks.install.dismissed";

export function isStandaloneDisplay(): boolean {
  if (typeof window === "undefined") return false;
  const modes = ["standalone", "fullscreen", "minimal-ui"];
  if (modes.some((mode) => window.matchMedia(`(display-mode: ${mode})`).matches)) return true;
  return Boolean((window.navigator as Navigator & { standalone?: boolean }).standalone);
}

export function installDismissed(): boolean {
  try {
    return localStorage.getItem(DISMISS_KEY) === "1";
  } catch {
    return false;
  }
}

export function rememberInstallDismissed() {
  try {
    localStorage.setItem(DISMISS_KEY, "1");
  } catch {
    /* private mode can block storage; the banner can return next visit */
  }
}

/** Capture the Android install event before React mounts, so the banner is not missed. */
export function captureInstallPrompt() {
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    window.__spicebooksInstall = event as BeforeInstallPromptEvent;
    window.dispatchEvent(new Event("spicebooks-install-ready"));
  });
  window.addEventListener("appinstalled", () => {
    window.__spicebooksInstall = undefined;
    window.dispatchEvent(new Event("spicebooks-install-ready"));
  });
}
