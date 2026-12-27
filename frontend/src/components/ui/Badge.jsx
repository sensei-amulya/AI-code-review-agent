export function Badge({ children, tone = "neutral", className = "" }) {
  const tones = {
    neutral: "border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
    accent: "border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent-primary)]",
    critical: "border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] text-[var(--sev-critical-text)]",
    high: "border-[var(--sev-high-border)] bg-[var(--sev-high-bg)] text-[var(--sev-high-text)]",
    medium: "border-[var(--sev-medium-border)] bg-[var(--sev-medium-bg)] text-[var(--sev-medium-text)]",
    low: "border-[var(--sev-low-border)] bg-[var(--sev-low-bg)] text-[var(--sev-low-text)]",
    info: "border-[var(--sev-info-border)] bg-[var(--sev-info-bg)] text-[var(--sev-info-text)]",
  };

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium leading-tight ${tones[tone] || tones.neutral} ${className}`}
    >
      {children}
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const norm = String(severity || "Medium").trim().toLowerCase();
  const tone =
    norm === "critical"
      ? "critical"
      : norm === "high"
        ? "high"
        : norm === "medium"
          ? "medium"
          : norm === "low"
            ? "low"
            : "info";

  return <Badge tone={tone}>{severity || "Medium"}</Badge>;
}
