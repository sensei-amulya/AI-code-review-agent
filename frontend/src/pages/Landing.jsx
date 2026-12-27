import { Link } from "react-router-dom";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { IconArrowRight, IconCode, IconGraph, IconShield } from "../components/ui/Icons";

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
    icon: IconCode,
    title: "Language-Aware Structural Parsing",
    detail:
      "Parses Python AST, JavaScript/JSX and TypeScript/TSX via Tree-sitter, and C# (.NET) structures—chunking by function and class rather than arbitrary line splits.",
  },
  {
    icon: IconShield,
    title: "OWASP & Static Security Scanners",
    detail:
      "Combines built-in OWASP Top 10 pattern detection with Ruff, Bandit, pip-audit, ESLint, npm audit, and Semgrep, attaching surrounding source lines to every finding.",
  },
  {
    icon: IconGraph,
    title: "Graph-Augmented Cross-File RAG",
    detail:
      "Pairs FAISS vector retrieval with 1-hop Knowledge Graph expansion (CALLS, EXTENDS, IMPLEMENTS, IMPORTS) so the LLM sees connected files before reviewing.",
  },
  {
    icon: IconGraph,
    title: "Interactive Knowledge Graph",
    detail:
      "Visualize repositories, files, classes, functions, libraries, and detected issues in an interactive force-directed graph with live search and node inspection.",
  },
  {
    icon: IconShield,
    title: "Focused Review Presets & Fixes",
    detail:
      "Switch between Full Review, Security Audit, Performance, Bug Hunt, or custom queries—complete with line numbers, severity triage, and suggested fixes.",
  },
  {
    icon: IconCode,
    title: "SARIF, Markdown & JSON Export",
    detail:
      "Browse past analyses with severity breakdowns, reopen any historical run directly in the Report view, or export SARIF 2.1.0, Markdown, and JSON reports.",
  },
];

const PIPELINE = [
  {
    step: "01",
    title: "Select & Upload",
    desc: "Paste a GitHub URL or upload a ZIP archive and choose your repository's language.",
  },
  {
    step: "02",
    title: "Parse, Scan & Index",
    desc: "Extracts AST symbols, runs static security tools, and builds FAISS + Knowledge Graph.",
  },
  {
    step: "03",
    title: "Review & Explore",
    desc: "Inspect prioritized findings, suggested fixes, and cross-file dependencies.",
  },
];

function Landing() {
  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <div className="mx-auto max-w-6xl space-y-14 px-4 py-10 sm:px-6 sm:py-16">
        {/* Hero */}
        <section className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="space-y-5 lg:col-span-7">
            <Badge tone="accent" className="rounded-full px-3 py-1">
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent-primary)]" />
              Multi-Language Static &amp; AI Code Intelligence
            </Badge>

            <h1 className="text-3xl font-bold tracking-tight text-[var(--text-primary)] sm:text-4xl lg:text-[42px] lg:leading-[1.15]">
              Code reviews grounded in AST parsing, security scanners, and knowledge graphs.
            </h1>

            <p className="max-w-xl text-sm leading-relaxed text-[var(--text-secondary)] sm:text-[15px]">
              Analyze Python, JavaScript, TypeScript, and C# (.NET) repositories in one unified
              workflow—combining deterministic static analysis with Graph-Augmented RAG and LLM
              reviews.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to="/upload">
                <Button size="lg">
                  Start Code Review
                  <IconArrowRight />
                </Button>
              </Link>
              <Link to="/graph">
                <Button variant="secondary" size="lg">
                  Explore Knowledge Graph
                </Button>
              </Link>
              <Link
                to="/history"
                className="px-2 py-2 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--accent-primary)]"
              >
                View History →
              </Link>
            </div>
          </div>

          {/* Pipeline Preview Card */}
          <div className="lg:col-span-5">
            <Card className="p-5 sm:p-6">
              <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Analysis Pipeline
                </span>
                <span className="font-mono text-[11px] text-[var(--accent-primary)]">
                  FAISS · Graph · OWASP
                </span>
              </div>

              <div className="mt-3.5 space-y-2.5">
                {[
                  ["01", "AST / Tree-sitter", "Functions, classes, imports, calls"],
                  ["02", "Static Security", "OWASP checks, Ruff, Bandit, ESLint"],
                  ["03", "Graph-Augmented RAG", "FAISS + 1-hop cross-file context"],
                  ["04", "Unified Report", "Severity triage, snippets & SARIF"],
                ].map(([num, label, desc]) => (
                  <div
                    key={label}
                    className="flex items-center justify-between gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="font-mono text-[11px] font-semibold text-[var(--accent-primary)]">
                        {num}
                      </span>
                      <span className="text-xs font-semibold text-[var(--text-primary)]">
                        {label}
                      </span>
                    </div>
                    <span className="text-right text-[11px] text-[var(--text-secondary)]">
                      {desc}
                    </span>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </section>

        {/* Supported Languages */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Supported Languages &amp; Ecosystems
            </h2>
            <span className="font-mono text-xs text-[var(--text-muted)]">4 runtimes</span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {LANGUAGES.map((lang) => (
              <Card key={lang.badge} hover className="p-4">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--accent-border)] bg-[var(--accent-tint)] font-mono text-[11px] font-semibold text-[var(--accent-primary)]">
                    {lang.badge}
                  </span>
                  <span className="text-sm font-semibold text-[var(--text-primary)]">
                    {lang.name}
                  </span>
                </div>
                <p className="mt-3 text-xs text-[var(--text-secondary)]">{lang.stack}</p>
                <p className="mt-1 font-mono text-[11px] text-[var(--text-muted)]">{lang.parser}</p>
              </Card>
            ))}
          </div>
        </section>

        {/* Core Capabilities */}
        <section className="space-y-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Platform Capabilities
          </h2>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <Card key={feat.title} hover className="p-5">
                  <div className="mb-3 flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--accent-primary)]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">{feat.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                    {feat.detail}
                  </p>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Workflow & Bottom CTA */}
        <Card className="p-6 sm:p-8">
          <div className="grid gap-6 sm:grid-cols-3">
            {PIPELINE.map((item) => (
              <div key={item.step} className="space-y-1.5">
                <div className="font-mono text-xs font-semibold text-[var(--accent-primary)]">
                  {item.step}
                </div>
                <div className="text-sm font-semibold text-[var(--text-primary)]">{item.title}</div>
                <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{item.desc}</p>
              </div>
            ))}
          </div>

          <div className="mt-7 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--border-subtle)] pt-5">
            <div>
              <div className="text-sm font-semibold text-[var(--text-primary)]">
                Ready to inspect a repository?
              </div>
              <div className="text-xs text-[var(--text-secondary)]">
                Clone from GitHub or upload a ZIP archive to begin.
              </div>
            </div>
            <Link to="/upload">
              <Button size="md">
                Upload Repository
                <IconArrowRight />
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}

export default Landing;
