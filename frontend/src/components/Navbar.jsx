import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { IconCode, IconGraph, IconHistory, IconShield, IconUpload } from "./ui/Icons";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: IconCode },
  { to: "/upload", label: "Upload", icon: IconUpload },
  { to: "/report", label: "Reports", icon: IconShield },
  { to: "/graph", label: "Graph", icon: IconGraph },
  { to: "/history", label: "History", icon: IconHistory },
  { to: "/pricing", label: "Plans", icon: IconShield },
];

function Navbar() {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, usage } = useAuth();

  return (
    <nav
      aria-label="Primary"
      className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/92 backdrop-blur-md"
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-2.5 sm:px-6">
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5 text-sm font-semibold tracking-tight text-[var(--text-primary)] transition-opacity hover:opacity-85"
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--accent-primary)] font-mono text-[11px] font-semibold text-white shadow-[0_1px_2px_rgba(20,83,67,0.2)]">
            &lt;/&gt;
          </span>
          <span>Bugsniff</span>
          <span className="hidden rounded border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-1.5 py-0.5 font-mono text-[10px] font-medium text-[var(--text-muted)] sm:inline-block">
            v2.0
          </span>
        </Link>

        {/* Desktop Nav */}
        <div className="hidden items-center gap-1 md:flex">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.to;
            const Icon = item.icon;
            return (
              <Link
                key={item.to}
                to={item.to}
                aria-current={active ? "page" : undefined}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all duration-150 ${
                  active
                    ? "border border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent-primary)]"
                    : "border border-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{item.label}</span>
              </Link>
            );
          })}
          <Link
            to="/pricing"
            className="ml-2 inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[11px] font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)]"
          >
            {user ? (
              <>
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent-primary)]" />
                <span className="uppercase">{user.plan}</span>
                <span className="font-mono text-[var(--text-muted)]">
                  {usage?.reviews_used ?? 0}/{user.plan_details?.reviews_per_month ?? 5}
                </span>
              </>
            ) : (
              <span>Sign In</span>
            )}
          </Link>
        </div>

        {/* Mobile Toggle */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
          className="inline-flex items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] md:hidden cursor-pointer"
        >
          {mobileOpen ? "Close" : "Menu"}
        </button>
      </div>

      {/* Mobile Nav Drawer */}
      {mobileOpen && (
        <div className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2.5 md:hidden">
          <div className="flex flex-col gap-1">
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.to;
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                    active
                      ? "bg-[var(--accent-tint)] text-[var(--accent-primary)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
            <Link
              to="/pricing"
              onClick={() => setMobileOpen(false)}
              className="mt-1 flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-xs font-medium text-[var(--text-primary)]"
            >
              {user ? (
                <>
                  <span className="uppercase">{user.plan} Plan</span>
                  <span className="font-mono text-[var(--text-muted)]">
                    {usage?.reviews_used ?? 0}/{user.plan_details?.reviews_per_month ?? 5}
                  </span>
                </>
              ) : (
                <span>Sign In / Plans</span>
              )}
            </Link>
          </div>
        </div>
      )}
    </nav>
  );
}

export default Navbar;
