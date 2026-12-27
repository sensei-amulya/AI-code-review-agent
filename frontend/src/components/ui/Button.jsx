export function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  ...props
}) {
  const base =
    "inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-all duration-150 cursor-pointer disabled:cursor-not-allowed disabled:opacity-55";

  const sizes = {
    sm: "px-2.5 py-1.5 text-xs",
    md: "px-4 py-2 text-xs sm:text-[13px]",
    lg: "px-5 py-2.5 text-sm",
  };

  const variants = {
    primary:
      "bg-[var(--accent-primary)] text-white hover:bg-[var(--accent-hover)] shadow-[0_1px_2px_rgba(20,83,67,0.18)]",
    secondary:
      "border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:border-[var(--border-strong)] hover:bg-[var(--bg-subtle)]",
    ghost:
      "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]",
    danger:
      "border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] text-[var(--sev-critical-text)] hover:brightness-95",
  };

  return (
    <button
      type={type}
      className={`${base} ${sizes[size] || sizes.md} ${variants[variant] || variants.primary} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
