export function Card({ children, className = "", hover = false, ...props }) {
  return (
    <div
      className={`rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-[var(--shadow-card)] ${
        hover ? "transition-all duration-150 hover:border-[var(--border-strong)]" : ""
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}
