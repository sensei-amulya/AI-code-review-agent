import { useCallback, useEffect, useState } from "react";
import { API_URL } from "../api/report";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { getAuthHeaders, useAuth } from "../context/useAuth";

function Pricing() {
  const { user, usage, login, register, logout, refreshSession } = useAuth();
  const [plans, setPlans] = useState([]);
  const [apiKeys, setApiKeys] = useState([]);
  const [authMode, setAuthMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [newKeyName, setNewKeyName] = useState("");
  const [createdRawKey, setCreatedRawKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("canceled") ? "Checkout was canceled. Your current plan is unchanged." : "";
  });
  const [notice, setNotice] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const upgraded = params.get("upgraded");
    return upgraded ? `Subscription updated to ${upgraded.toUpperCase()} plan.` : "";
  });

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/billing/plans`)
      .then((r) => r.json())
      .then((data) => {
        if (!cancelled && Array.isArray(data.plans)) {
          setPlans(data.plans);
        }
      })
      .catch(() => {});
    const params = new URLSearchParams(window.location.search);
    if (params.get("upgraded")) {
      refreshSession();
    }
    return () => {
      cancelled = true;
    };
  }, [refreshSession]);

  const loadApiKeys = useCallback(async () => {
    if (!user) {
      setApiKeys([]);
      return;
    }
    try {
      const res = await fetch(`${API_URL}/auth/api-keys`, { headers: getAuthHeaders() });
      const data = await res.json().catch(() => ({}));
      if (res.ok && Array.isArray(data.api_keys)) {
        setApiKeys(data.api_keys);
      }
    } catch {
      // Ignore transient key fetch failure
    }
  }, [user]);

  useEffect(() => {
    let cancelled = false;
    if (!user) return;
    fetch(`${API_URL}/auth/api-keys`, { headers: getAuthHeaders() })
      .then((r) => r.json())
      .then((data) => {
        if (!cancelled && Array.isArray(data.api_keys)) {
          setApiKeys(data.api_keys);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [user]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (authMode === "login") {
        await login(email, password);
        setNotice("Signed in.");
      } else {
        await register(email, password, name);
        setNotice("Account created on Starter plan.");
      }
      setPassword("");
    } catch (err) {
      setError(err?.message || "Authentication failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpgrade = async (planId) => {
    setError("");
    setNotice("");
    if (!user) {
      setError("Please sign in or create an account first to select a plan.");
      return;
    }
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/billing/checkout`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ plan: planId }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success) {
        throw new Error(data.message || "Upgrade failed.");
      }
      if (data.checkout_url) {
        window.location.assign(data.checkout_url);
        return;
      }
      await refreshSession();
      setNotice(data.message || `Switched to ${planId} plan.`);
    } catch (err) {
      setError(err?.message || "Unable to process upgrade.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateKey = async (e) => {
    e.preventDefault();
    setError("");
    setCreatedRawKey("");
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/auth/api-keys`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ name: newKeyName.trim() || "CI / CLI Key" }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success) {
        throw new Error(data.message || "Failed to create API key.");
      }
      setCreatedRawKey(data.api_key?.api_key || "");
      setNewKeyName("");
      await loadApiKeys();
    } catch (err) {
      setError(err?.message || "Unable to create API key.");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteKey = async (keyId) => {
    setError("");
    try {
      const res = await fetch(`${API_URL}/auth/api-keys/${keyId}`, {
        method: "DELETE",
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        await loadApiKeys();
      }
    } catch {
      // ignore
    }
  };

  const reviewsUsed = usage?.reviews_used ?? 0;
  const reviewsLimit = user?.plan_details?.reviews_per_month ?? 5;
  const usagePct = Math.min(100, Math.round((reviewsUsed / Math.max(1, reviewsLimit)) * 100));

  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <Badge tone="accent" className="mb-2">Plans, Usage &amp; API Keys</Badge>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              Scale Bugsniff for your repositories
            </h1>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Metered AI + static security reviews, CI/CD API keys, and flexible monthly quotas.
            </p>
          </div>
          {user && (
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-xs text-[var(--text-secondary)]">{user.email}</span>
              <Button size="sm" variant="secondary" onClick={logout}>
                Sign out
              </Button>
            </div>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-4 py-2.5 text-xs text-[var(--sev-critical-text)]"
          >
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-lg border border-[var(--accent-border)] bg-[var(--accent-tint)] px-4 py-2.5 text-xs text-[var(--accent-primary)]">
            {notice}
          </div>
        )}

        {/* Account / Usage or Sign In */}
        {user ? (
          <div className="grid gap-4 lg:grid-cols-12">
            <Card className="p-5 lg:col-span-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Monthly Quota ({usage?.month || "current"})
                </span>
                <Badge tone="accent">{user.plan_details?.name || user.plan}</Badge>
              </div>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="font-mono text-2xl font-bold text-[var(--text-primary)] tabular-nums">
                  {reviewsUsed}
                </span>
                <span className="font-mono text-xs text-[var(--text-muted)]">
                  / {reviewsLimit} AI reviews
                </span>
              </div>
              <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                <div
                  className="h-full rounded-full bg-[var(--accent-primary)] transition-all"
                  style={{ width: `${usagePct}%` }}
                />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 border-t border-[var(--border-subtle)] pt-3 text-xs">
                <div>
                  <div className="text-[var(--text-muted)]">Repo Scans</div>
                  <div className="font-mono font-semibold text-[var(--text-primary)] tabular-nums">
                    {usage?.scans_used ?? 0}
                  </div>
                </div>
                <div>
                  <div className="text-[var(--text-muted)]">LLM Tokens</div>
                  <div className="font-mono font-semibold text-[var(--text-primary)] tabular-nums">
                    {(usage?.tokens_used ?? 0).toLocaleString()}
                  </div>
                </div>
              </div>
            </Card>

            <Card className="p-5 lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-[var(--text-primary)]">API Keys (CI / CLI)</h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Pass via <code className="font-mono">X-API-Key</code> header for automated PR checks.
                  </p>
                </div>
                <Badge>{apiKeys.length} / {user.plan_details?.max_api_keys ?? 1} used</Badge>
              </div>

              <form onSubmit={handleCreateKey} className="mt-3 flex flex-wrap gap-2">
                <input
                  type="text"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  placeholder="Key label (e.g. GitHub Actions)"
                  className="min-w-[180px] flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-primary)] focus:outline-none"
                />
                <Button type="submit" size="sm" disabled={busy}>
                  Generate Key
                </Button>
              </form>

              {createdRawKey && (
                <div className="mt-3 rounded-lg border border-[var(--accent-border)] bg-[var(--accent-tint)] p-3 text-xs">
                  <div className="font-medium text-[var(--accent-primary)]">
                    Copy your new API key now (shown once):
                  </div>
                  <code className="mt-1 block break-all font-mono text-[11px] text-[var(--text-primary)]">
                    {createdRawKey}
                  </code>
                </div>
              )}

              <div className="mt-3 space-y-1.5">
                {apiKeys.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">No API keys created yet.</p>
                ) : (
                  apiKeys.map((k) => (
                    <div
                      key={k.id}
                      className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <span className="font-medium text-[var(--text-primary)]">{k.name}</span>
                        <span className="ml-2 font-mono text-[11px] text-[var(--text-muted)]">
                          {k.key_prefix}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteKey(k.id)}
                        className="cursor-pointer text-[11px] font-medium text-[var(--sev-critical-text)] hover:underline"
                      >
                        Revoke
                      </button>
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>
        ) : (
          <Card className="mx-auto max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                {authMode === "login" ? "Sign in to Bugsniff" : "Create your Bugsniff account"}
              </h2>
              <button
                type="button"
                onClick={() => {
                  setAuthMode((m) => (m === "login" ? "register" : "login"));
                  setError("");
                }}
                className="cursor-pointer text-xs font-medium text-[var(--accent-primary)] hover:underline"
              >
                {authMode === "login" ? "Create account" : "Have an account?"}
              </button>
            </div>
            <form onSubmit={handleAuthSubmit} className="space-y-3">
              {authMode === "register" && (
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Full name"
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
                />
              )}
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
              />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password (min 8 characters)"
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
              />
              <Button type="submit" className="w-full" disabled={busy}>
                {authMode === "login" ? "Sign In" : "Create Free Account"}
              </Button>
            </form>
          </Card>
        )}

        {/* Pricing Tiers */}
        <div className="grid gap-4 md:grid-cols-3">
          {plans.map((plan) => {
            const isCurrent = user?.plan === plan.id;
            return (
              <Card
                key={plan.id}
                className={`flex flex-col justify-between p-6 ${
                  plan.id === "pro" ? "border-[var(--accent-primary)] ring-1 ring-[var(--accent-primary)]/15" : ""
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-[var(--text-primary)]">{plan.name}</h3>
                    {plan.id === "pro" && <Badge tone="accent">Popular</Badge>}
                  </div>
                  <div className="mt-3 flex items-baseline gap-1">
                    <span className="font-mono text-2xl font-bold text-[var(--text-primary)]">
                      ${plan.price_monthly_usd}
                    </span>
                    <span className="text-xs text-[var(--text-muted)]">/month</span>
                  </div>
                  <ul className="mt-4 space-y-2 text-xs text-[var(--text-secondary)]">
                    {(plan.features || []).map((feat, idx) => (
                      <li key={idx} className="flex items-start gap-2">
                        <span className="mt-0.5 text-[var(--accent-primary)]">✓</span>
                        <span>{feat}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <Button
                  className="mt-6 w-full"
                  variant={isCurrent ? "secondary" : plan.id === "pro" ? "primary" : "secondary"}
                  disabled={busy || isCurrent}
                  onClick={() => handleUpgrade(plan.id)}
                >
                  {isCurrent ? "Current Plan" : plan.price_monthly_usd === 0 ? "Switch to Starter" : `Upgrade to ${plan.name}`}
                </Button>
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default Pricing;
