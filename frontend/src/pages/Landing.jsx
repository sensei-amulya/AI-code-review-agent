import { Link } from "react-router-dom";

const LANGUAGES = [
  {
    badge: "PY",
    name: "Python",
    stack: "Django, Flask, FastAPI",
    parser: "Python AST + Ruff & Bandit",
  },
  {
    badge: "JS",
    name: "JavaScript",
    stack: "Node.js, Express, React JSX",
    parser: "Tree-sitter + ESLint & npm audit",
  },
  {
    badge: "TS",
    name: "TypeScript",
    stack: "Next.js, React TSX, Node.js",
    parser: "Tree-sitter TS/TSX + Type Graph",
  },
  {
    badge: "C#",
    name: "C# (.NET)",
    stack: "ASP.NET Core, Blazor, EF Core",
    parser: "Structural Parser + NuGet & OWASP",
  },
];

const FEATURES = [
  {
    title: "Language-Aware Structural Parsing",
    detail:
      "Parses Python AST, JavaScript/JSX and TypeScript/TSX via Tree-sitter, and C# (.NET) structures—chunking by function and class rather than arbitrary line splits.",
  },
  {
    title: "OWASP & Static Security Scanners",
    detail:
      "Combines built-in OWASP Top 10 pattern detection with Ruff, Bandit, pip-audit, ESLint, npm audit, and Semgrep, attaching surrounding source lines to every finding.",
  },
  {
    title: "Graph-Augmented Cross-File RAG",
    detail:
      "Pairs FAISS vector retrieval with 1-hop Knowledge Graph expansion (CALLS, EXTENDS, IMPLEMENTS, IMPORTS) so the LLM sees connected files before reviewing.",
  },
  {
    title: "Interactive Knowledge Graph",
    detail:
      "Visualize repositories, files, classes, functions, libraries, and detected issues in an interactive force-directed graph with node inspection.",
  },
  {
    title: "Focused Review Presets & Fixes",
    detail:
      "Switch between Full Review, Security Audit, Performance, Bug Hunt, or custom questions—complete with line numbers and suggested code fixes.",
  },
  {
    title: "Review History & JSON Export",
    detail:
      "Browse past analyses with severity breakdowns, reopen any historical run directly in the Report view, or export structured JSON reports.",
  },
];

const PIPELINE = [
  {
    step: "01",
    title: "Select & Upload",
    desc: "Paste a GitHub URL or upload a ZIP archive and choose your language.",
  },
  {
    step: "02",
    title: "Parse, Scan & Index",
    desc: "Extracts AST symbols, runs static security tools, builds FAISS + graph.",
  },
  {
    step: "03",
    title: "Review & Explore",
    desc: "Inspect prioritized findings, suggested fixes, and the Knowledge Graph.",
  },
];

function Landing() {
  return (
    <div className="min-h-[calc(100vh-49px)] bg-slate-50 text-slate-900">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14 space-y-12">
        {/* Hero */}
        <section className="grid gap-8 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 text-[11px] font-medium text-slate-600">
              <span className="h-1.5 w-1.5 rounded-full bg-slate-900" />
              Multi-Language Static &amp; AI Code Intelligence
            </div>

            <h1 className="text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl leading-tight">
              Code reviews grounded in AST parsing, security scanners, and knowledge graphs.
            </h1>

            <p className="max-w-xl text-sm leading-relaxed text-slate-600">
              Analyze Python, JavaScript, TypeScript, and C# (.NET) repositories in one unified
              workflow—combining deterministic static analysis with Graph-Augmented RAG and LLM
              reviews.
            </p>

            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <Link
                to="/upload"
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
              >
                Start Code Review
              </Link>
              <Link
                to="/graph"
                className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:text-slate-900"
              >
                Explore Knowledge Graph
              </Link>
              <Link
                to="/history"
                className="rounded-lg px-3 py-2 text-xs font-medium text-slate-500 transition-colors duration-150 hover:text-slate-900"
              >
                View History →
              </Link>
            </div>
          </div>

          {/* Minimal Architecture Preview Card */}
          <div className="lg:col-span-5">
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                <span className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                  Analysis Pipeline
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  FAISS · Graph · OWASP
                </span>
              </div>

              <div className="space-y-2">
                {[
                  ["AST / Tree-sitter", "Functions, classes, imports, calls"],
                  ["Static Security", "OWASP checks, Ruff, Bandit, ESLint"],
                  ["Graph-Augmented RAG", "FAISS + 1-hop cross-file context"],
                  ["Unified Report", "Severity triage, snippets & fixes"],
                ].map(([label, desc]) => (
                  <div
                    key={label}
                    className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2"
                  >
                    <span className="text-xs font-medium text-slate-800">{label}</span>
                    <span className="text-[11px] text-slate-500 text-right">{desc}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Supported Languages */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Supported Languages &amp; Ecosystems
            </h2>
            <span className="text-xs text-slate-400">4 languages</span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {LANGUAGES.map((lang) => (
              <div
                key={lang.badge}
                className="rounded-xl border border-slate-200 bg-white p-4 transition-colors duration-150 hover:border-slate-300"
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-slate-50 font-mono text-[11px] font-semibold text-slate-800">
                    {lang.badge}
                  </span>
                  <span className="text-sm font-semibold text-slate-900">{lang.name}</span>
                </div>
                <p className="mt-2.5 text-xs text-slate-600">{lang.stack}</p>
                <p className="mt-1 font-mono text-[11px] text-slate-400">{lang.parser}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Core Features */}
        <section className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Platform Capabilities
          </h2>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => (
              <div
                key={feat.title}
                className="rounded-xl border border-slate-200 bg-white p-4 transition-colors duration-150 hover:border-slate-300"
              >
                <h3 className="text-sm font-semibold text-slate-900">{feat.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{feat.detail}</p>
              </div>
            ))}
          </div>
        </section>

        {/* How It Works */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="grid gap-5 sm:grid-cols-3">
            {PIPELINE.map((item) => (
              <div key={item.step} className="space-y-1">
                <div className="font-mono text-[11px] font-medium text-slate-400">
                  {item.step}
                </div>
                <div className="text-sm font-semibold text-slate-900">{item.title}</div>
                <p className="text-xs leading-relaxed text-slate-500">{item.desc}</p>
              </div>
            ))}
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <div>
              <div className="text-sm font-medium text-slate-900">
                Ready to inspect a repository?
              </div>
              <div className="text-xs text-slate-500">
                Clone from GitHub or upload a ZIP archive to begin.
              </div>
            </div>
            <Link
              to="/upload"
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
            >
              Upload Repository
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}

export default Landing;
