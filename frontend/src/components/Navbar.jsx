import { Link, useLocation } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Home" },
  { to: "/upload", label: "Upload" },
  { to: "/report", label: "Reports" },
  { to: "/graph", label: "Graph" },
  { to: "/history", label: "History" },
];

function Navbar() {
  const { pathname } = useLocation();

  return (
    <nav
      aria-label="Primary"
      className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs"
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-2.5 sm:px-6">
        <Link
          to="/"
          className="flex items-center gap-2 text-sm font-semibold tracking-tight text-slate-900 transition-colors duration-150 hover:text-slate-700"
        >
          <span className="flex h-6 w-6 items-center justify-center rounded border border-slate-300 bg-slate-900 font-mono text-[11px] font-medium text-white">
            &lt;/&gt;
          </span>
          <span>AI Code Review</span>
        </Link>

        <div className="flex items-center gap-1">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                aria-current={active ? "page" : undefined}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors duration-150 ${
                  active
                    ? "border-slate-200 bg-slate-100 text-slate-900"
                    : "border-transparent text-slate-500 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}

export default Navbar;
