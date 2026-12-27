import { Card } from "./Card";

export function EmptyState({ icon, title, description, actions }) {
  return (
    <Card className="mx-auto max-w-md p-8 text-center">
      {icon && (
        <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]">
          {icon}
        </div>
      )}
      <h2 className="text-sm font-semibold text-[var(--text-primary)]">{title}</h2>
      {description && (
        <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
          {description}
        </p>
      )}
      {actions && (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          {actions}
        </div>
      )}
    </Card>
  );
}
