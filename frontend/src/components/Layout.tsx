import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { InstallPrompt, OfflineBanner } from "./PwaChrome";

const LINKS = [
  { to: "/", label: "Today", icon: "⌂" },
  { to: "/sales", label: "Sales", icon: "₹" },
  { to: "/materials", label: "Stock", icon: "▦" },
  { to: "/menu", label: "Menu", icon: "☰" },
  { to: "/locality", label: "Area", icon: "⌖" },
  { to: "/advisor", label: "Grow", icon: "↑" },
];

const ACCOUNT_LINK = { to: "/account", label: "Account", icon: "☺" };

export default function Layout() {
  const { user, logout } = useAuth();
  const shop = user?.shop;
  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="hidden bg-ink text-stone-100 md:flex md:flex-col md:justify-between md:px-4 md:py-6">
        <div>
          <p className="px-3 font-display text-2xl text-white">SpiceBooks</p>
          <p className="px-3 pb-6 text-xs text-stone-400">Daily books for the counter</p>
          <nav className="flex flex-col gap-1">
            {LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === "/"}
                className={({ isActive }) =>
                  `rounded-xl px-3 py-2.5 text-sm font-medium ${isActive ? "bg-saffron text-white" : "text-stone-300 hover:bg-white/10"}`
                }
              >
                {link.label}
              </NavLink>
            ))}
            <NavLink
              to={ACCOUNT_LINK.to}
              className={({ isActive }) =>
                `rounded-xl px-3 py-2.5 text-sm font-medium ${isActive ? "bg-saffron text-white" : "text-stone-300 hover:bg-white/10"}`
              }
            >
              Account & Security
            </NavLink>
          </nav>
        </div>
        <div className="px-3">
          <p className="truncate text-sm font-semibold text-white">{shop?.name}</p>
          <p className="truncate text-xs text-stone-400">{user?.email}</p>
          <button onClick={logout} className="mt-3 text-xs font-semibold text-orange-200">
            Sign out
          </button>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line/80 bg-paper/90 px-4 py-2 backdrop-blur md:hidden" style={{ paddingTop: "max(0.5rem, env(safe-area-inset-top))" }}>
          <div className="min-w-0">
            <p className="font-display text-lg leading-none">SpiceBooks</p>
            <p className="max-w-[200px] truncate text-xs text-stone-500">{shop?.name}</p>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <NavLink
              to="/account"
              className={({ isActive }) =>
                `inline-flex min-h-11 items-center rounded-xl px-3 text-sm font-semibold ${isActive ? "bg-orange-50 text-saffron" : "text-ink"}`
              }
            >
              Account
            </NavLink>
            <button onClick={logout} className="inline-flex min-h-11 items-center rounded-xl px-3 text-sm font-semibold text-chili">
              Sign out
            </button>
          </div>
        </header>
        <OfflineBanner />
        <InstallPrompt />
        <main className="mx-auto w-full max-w-6xl px-4 pb-[calc(6.75rem+env(safe-area-inset-bottom))] pt-4 md:px-8 md:pb-10 md:pt-8">
          <Outlet />
        </main>
      </div>
      <nav
        aria-label="Shop sections"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-6 border-t border-line bg-white/95 px-1 pt-1 backdrop-blur md:hidden"
        style={{ paddingBottom: "max(0.35rem, env(safe-area-inset-bottom))" }}
      >
        {LINKS.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.to === "/"}
            className={({ isActive }) =>
              `flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-xl px-0.5 text-[11px] font-semibold ${isActive ? "bg-orange-50 text-saffron" : "text-stone-500"}`
            }
          >
            <span className="text-base leading-none">{link.icon}</span>
            {link.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
