export function SkeletonBlock({ className = "h-4 w-full" }) {
  return (
    <div
      className={`animate-pulse rounded-md bg-[var(--bg-subtle)] ${className}`}
      aria-hidden="true"
    />
  );
}
