import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";
import { getAuthHeaders, useAuth } from "../context/useAuth";
import { Badge, SeverityBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { IconDownload, IconGraph, IconShield } from "../components/ui/Icons";
import { SkeletonBlock } from "../components/ui/Skeleton";

const DEFAULT_QUERY = "Generate a complete code review and security report.";

const REVIEW_PRESETS = [
  { label: "Full Review", query: DEFAULT_QUERY },
  {
    label: "Security Audit",
    query: "Focus on OWASP Top 10 security vulnerabilities, injection, auth, and secrets.",
  },
  {
    label: "Performance",
    query: "Identify performance bottlenecks, N+1 queries, and inefficient loops.",
  },
  {
    label: "Bug Hunt",
    query: "Find logic bugs, null/undefined errors, and unhandled exceptions.",
  },
];

const SOURCE_TABS = [
  { id: "all", label: "All Findings" },
  { id: "ai_review", label: "AI Review" },
  { id: "security", label: "Security" },
  { id: "static_analysis", label: "Static Tools" },
];

function matchesSourceFilter(issue, filter) {
  if (filter === "all") return true;
  if (filter === "security") {
    return issue.category === "security" || Boolean(issue.owasp_category);
  }
  return issue.source === filter;
}

function getRepoDisplayName(report, repoId) {
  const fromReport = report?.project_structure?.repository || report?.repository_name;
  const fromStorage = localStorage.getItem("repo_name");
  if (fromReport && fromReport !== repoId) return fromReport;
  if (fromStorage && fromStorage !== repoId) return fromStorage;
  return repoId ? `${repoId.slice(0, 8)}...` : null;
}

function Report() {
  const location = useLocation();
  const navigate = useNavigate();
  const { refreshSession } = useAuth();

  const preloadedReview = location.state?.preloadedReview || null;
  const routeRepoId = location.state?.repoId || null;
  const repoId = routeRepoId || localStorage.getItem("repo_id");
  const language = location.state?.language || localStorage.getItem("language");

  const [report, setReport] = useState(() => preloadedReview);
  const [loading, setLoading] = useState(() => !preloadedReview && Boolean(repoId));
  const [error, setError] = useState(null);
  const [isPreloaded, setIsPreloaded] = useState(() => Boolean(preloadedReview));
  const [modalTitle, setModalTitle] = useState("");
  const [modalContent, setModalContent] = useState("");
  const [modalPatch, setModalPatch] = useState("");
  const [modalFile, setModalFile] = useState("");
  const [copiedPatch, setCopiedPatch] = useState(false);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [focusFile, setFocusFile] = useState(() => location.state?.highlightFile || "");
  const [focusRule, setFocusRule] = useState(() => location.state?.highlightRule || "");
  const [activeQuery, setActiveQuery] = useState(DEFAULT_QUERY);
  const [customQuery, setCustomQuery] = useState("");

  const runReviewRequest = useCallback(
    async (queryText) => {
      if (!repoId) return null;
      const response = await fetch(`${API_URL}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({
          repo_id: repoId,
          language: language || undefined,
          query: queryText || DEFAULT_QUERY,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || data.success === false) {
        const err = new Error(data.message || data.error || `Request failed (${response.status})`);
        err.status = response.status;
        throw err;
      }
      refreshSession();
      return data.review || null;
    },
    [language, refreshSession, repoId]
  );

  const fetchReport = async (queryText) => {
    const nextQuery = queryText || DEFAULT_QUERY;
    setActiveQuery(nextQuery);
    setLoading(true);
    setError(null);
    try {
      const review = await runReviewRequest(nextQuery);
      if (review) {
        setReport(review);
        setIsPreloaded(false);
      }
    } catch (err) {
      setError(err?.message || "Unable to complete code review.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (preloadedReview || !repoId) return;

    let cancelled = false;
    (async () => {
      try {
        const review = await runReviewRequest(DEFAULT_QUERY);
        if (!cancelled && review) {
          setReport(review);
          setIsPreloaded(false);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(err?.message || "Unable to complete code review.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [preloadedReview, repoId, runReviewRequest]);

  useEffect(() => {
    if (!modalContent) return;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setModalTitle("");
        setModalContent("");
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [modalContent]);

  const openModal = (title, content, patch = "", filePath = "") => {
    setModalTitle(title);
    setModalContent(content);
    setModalPatch(patch || "");
    setModalFile(filePath || "");
    setCopiedPatch(false);
  };

  const closeModal = () => {
    setModalTitle("");
    setModalContent("");
    setModalPatch("");
    setModalFile("");
    setCopiedPatch(false);
  };

  const handleCopyPatch = async () => {
    if (!modalPatch) return;
    try {
      await navigator.clipboard.writeText(modalPatch);
      setCopiedPatch(true);
      setTimeout(() => setCopiedPatch(false), 1800);
    } catch {
      setCopiedPatch(false);
    }
  };

  const handleDownloadPatch = () => {
    if (!modalPatch) return;
    const baseName = (modalFile || "fix").split("/").pop().replace(/[^a-zA-Z0-9._-]/g, "_");
    const blob = new Blob([modalPatch], { type: "text/x-diff" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${baseName}.patch`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportJson = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `code-review-${report.language || "report"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportFormatted = async (fmt, ext) => {
    if (!report) return;
    try {
      const response = await fetch(`${API_URL}/review/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ review: report, format: fmt }),
      });
      if (!response.ok) return;
      const text = await response.text();
      const blob = new Blob([text], { type: response.headers.get("Content-Type") || "text/plain" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `code-review-${report.language || "report"}.${ext}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Export failed:", err);
    }
  };

  const renderLongText = (text, title) => {
    if (!text) return "-";
    if (text.length <= 96) return text;
    return (
      <>
        {text.substring(0, 96)}...
        <button
          type="button"
          onClick={() => openModal(title, text)}
          className="ml-1.5 text-[11px] font-medium text-[var(--accent-primary)] underline underline-offset-2 cursor-pointer"
        >
          Read more
        </button>
      </>
    );
  };

  if (loading && !report) {
    return (
      <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-6 sm:px-6">
        <div className="mx-auto max-w-7xl space-y-4">
          <div className="flex items-center justify-between">
            <SkeletonBlock className="h-6 w-48" />
            <SkeletonBlock className="h-8 w-56" />
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[1, 2, 3, 4, 5].map((i) => (
              <Card key={i} className="p-4">
                <SkeletonBlock className="h-3 w-16" />
                <SkeletonBlock className="mt-2 h-6 w-10" />
              </Card>
            ))}
          </div>
          <Card className="p-5 space-y-3">
            <SkeletonBlock className="h-4 w-40" />
            <SkeletonBlock className="h-10 w-full" />
            <SkeletonBlock className="h-10 w-full" />
            <SkeletonBlock className="h-10 w-full" />
          </Card>
        </div>
      </div>
    );
  }

  if (error && !report) {
    return (
      <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-12 sm:px-6">
        <EmptyState
          icon={<IconShield className="h-5 w-5" />}
          title="Unable to generate report"
          description={error}
          actions={
            <>
              {repoId && (
                <Button onClick={() => fetchReport(activeQuery)}>Retry</Button>
              )}
              <Link to="/upload">
                <Button variant="secondary">Upload Repository</Button>
              </Link>
            </>
          }
        />
      </div>
    );
  }

  if (!report) {
    return (
      <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-12 sm:px-6">
        <EmptyState
          icon={<IconShield className="h-5 w-5" />}
          title="No repository selected"
          description="Upload or clone a repository first, or open a saved review from History."
          actions={
            <>
              <Link to="/upload">
                <Button>Upload Repository</Button>
              </Link>
              <Link to="/history">
                <Button variant="secondary">View History</Button>
              </Link>
            </>
          }
        />
      </div>
    );
  }

  const issues = Array.isArray(report.issues) ? report.issues : [];
  const frameworks = Array.isArray(report.frameworks) ? report.frameworks : [];
  const recommendations = Array.isArray(report.recommendations)
    ? report.recommendations.filter(Boolean)
    : [];
  const crossFile = report.cross_file_context || {};
  const staticToolEntries =
    report.static_tools_status && typeof report.static_tools_status === "object"
      ? Object.entries(report.static_tools_status)
      : [];
  const summary = report.summary || {};
  const filteredIssues = issues.filter((issue) => {
    if (!matchesSourceFilter(issue, sourceFilter)) return false;
    const issueFile = issue.file_path || issue.file || "";
    const issueRule = issue.rule || issue.title || "";
    if (focusFile && issueFile !== focusFile && !issueFile.endsWith(focusFile)) return false;
    if (focusRule && !issueRule.toLowerCase().includes(focusRule.toLowerCase())) return false;
    return true;
  });
  const repoDisplayName = getRepoDisplayName(report, repoId);
  const totalCodeFiles = report.project_structure?.total_code_files;

  const summaryStats = [
    { label: "Critical", val: summary.critical ?? 0, dot: "bg-[#991B1B]" },
    { label: "High", val: summary.high ?? 0, dot: "bg-[#9A3412]" },
    { label: "Medium", val: summary.medium ?? 0, dot: "bg-[#854D0E]" },
    { label: "Low", val: summary.low ?? 0, dot: "bg-[#145343]" },
    { label: "Informational", val: summary.informational ?? 0, dot: "bg-[#7A7770]" },
  ];

  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-5 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-4">
        {/* Header & Exports */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)]">
                Code Review Report
              </h1>
              {repoDisplayName && (
                <Badge className="font-mono">{repoDisplayName}</Badge>
              )}
              {report.language && (
                <Badge tone="accent" className="uppercase">
                  {report.language}
                </Badge>
              )}
              {report.pr_info?.pr_number && (
                <Badge tone="accent" className="font-mono">
                  PR #{report.pr_info.pr_number} · {report.pr_info.head_branch}
                </Badge>
              )}
              {typeof totalCodeFiles === "number" && (
                <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                  {totalCodeFiles} {totalCodeFiles === 1 ? "file" : "files"}
                </span>
              )}
            </div>
            {report.overview && (
              <p className="mt-1 text-xs text-[var(--text-secondary)]">{report.overview}</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {frameworks.map((fw, idx) => (
              <Badge key={`${fw}-${idx}`}>{fw}</Badge>
            ))}
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate("/graph", { state: repoId ? { repoId } : undefined })}
            >
              <IconGraph className="h-3.5 w-3.5" />
              Graph
            </Button>
            <Button variant="secondary" size="sm" onClick={exportJson}>
              <IconDownload />
              JSON
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => exportFormatted("sarif", "sarif.json")}
            >
              SARIF
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => exportFormatted("markdown", "md")}
            >
              MD
            </Button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-3.5 py-2.5 text-xs text-[var(--sev-critical-text)]"
          >
            <span>{error}</span>
            <div className="flex items-center gap-2">
              {error.toLowerCase().includes("quota") || error.toLowerCase().includes("sign in") || error.toLowerCase().includes("authentication") ? (
                <Link to="/pricing">
                  <Button size="sm" variant="secondary">
                    Plans / Sign In
                  </Button>
                </Link>
              ) : null}
              {repoId && (
                <Button size="sm" variant="secondary" onClick={() => fetchReport(activeQuery)}>
                  Retry
                </Button>
              )}
            </div>
          </div>
        )}

        {/* Focus Query Bar */}
        <Card className="flex flex-wrap items-center justify-between gap-2.5 p-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {REVIEW_PRESETS.map((preset) => {
              const isSelected = !isPreloaded && activeQuery === preset.query;
              return (
                <button
                  key={preset.label}
                  type="button"
                  disabled={loading || !repoId}
                  onClick={() => fetchReport(preset.query)}
                  className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    isSelected
                      ? "bg-[var(--accent-primary)] text-white"
                      : "bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  } disabled:opacity-50`}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (customQuery.trim() && repoId) fetchReport(customQuery.trim());
            }}
            className="flex min-w-[220px] flex-1 items-center gap-1.5 sm:max-w-md"
          >
            <input
              type="text"
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              disabled={loading || !repoId}
              placeholder="Ask a specific review question..."
              className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-primary)] focus:outline-none"
            />
            <Button type="submit" size="sm" disabled={loading || !repoId || !customQuery.trim()}>
              {loading ? "Running..." : "Run"}
            </Button>
          </form>
        </Card>

        {report.llm_error && (
          <Card className="px-4 py-2.5 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold text-[var(--text-primary)]">AI review notice: </span>
            {report.llm_error}. Showing confirmed static analysis findings.
          </Card>
        )}

        {(report.overall_quality ||
          crossFile.relationships?.length > 0 ||
          crossFile.related_files?.length > 0) && (
          <Card className="px-4 py-3 text-xs leading-relaxed text-[var(--text-secondary)]">
            {report.overall_quality && (
              <span>
                <span className="font-semibold text-[var(--text-primary)]">Assessment: </span>
                {report.overall_quality}
              </span>
            )}
            {(crossFile.relationships?.length > 0 || crossFile.related_files?.length > 0) && (
              <span className={report.overall_quality ? "ml-2 text-[var(--text-muted)]" : ""}>
                · Graph-Augmented RAG inspected {crossFile.relationships?.length || 0} cross-file
                relationships
                {crossFile.related_files?.length > 0
                  ? ` across ${crossFile.related_files.join(", ")}`
                  : ""}
                .
              </span>
            )}
          </Card>
        )}

        {/* Severity KPI Strip */}
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {summaryStats.map((stat) => (
            <Card key={stat.label} className="px-4 py-3">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--text-muted)]">
                <span className={`h-2 w-2 rounded-full ${stat.dot}`} />
                <span>{stat.label}</span>
              </div>
              <div className="mt-1 font-mono text-xl font-semibold text-[var(--text-primary)] tabular-nums">
                {stat.val}
              </div>
            </Card>
          ))}
        </div>

        {/* Findings Table */}
        <Card className="p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {SOURCE_TABS.map((tab) => {
                const active = sourceFilter === tab.id;
                const count = issues.filter((item) => matchesSourceFilter(item, tab.id)).length;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setSourceFilter(tab.id)}
                    className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                      active
                        ? "bg-[var(--accent-primary)] text-white"
                        : "bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {tab.label} ({count})
                  </button>
                );
              })}
            </div>

            {staticToolEntries.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                {staticToolEntries.map(([tool, info]) => (
                  <Badge key={tool}>
                    {tool}: {info?.status === "ok" ? `${info.count ?? 0}` : info?.status || "ok"}
                  </Badge>
                ))}
              </div>
            )}
          </div>

          {(focusFile || focusRule) && (
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-xs">
              <span className="text-[var(--text-secondary)]">
                Focused from Knowledge Graph:{" "}
                <span className="font-mono text-[var(--text-primary)]">
                  {[focusFile, focusRule].filter(Boolean).join(" · ")}
                </span>
              </span>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setFocusFile("");
                  setFocusRule("");
                }}
              >
                Show all findings
              </Button>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                  <th className="px-3 py-2.5 text-left font-medium">File</th>
                  <th className="px-3 py-2.5 text-left font-medium">Line</th>
                  <th className="px-3 py-2.5 text-left font-medium">Source</th>
                  <th className="px-3 py-2.5 text-left font-medium">Rule / Title</th>
                  <th className="px-3 py-2.5 text-left font-medium">Category</th>
                  <th className="px-3 py-2.5 text-left font-medium">Severity</th>
                  <th className="px-3 py-2.5 text-left font-medium">Description</th>
                  <th className="px-3 py-2.5 text-left font-medium">Recommendation</th>
                  <th className="px-3 py-2.5 text-left font-medium">Code</th>
                </tr>
              </thead>
              <tbody>
                {filteredIssues.map((issue, index) => (
                  <tr
                    key={`${issue.file_path || issue.file || "unknown"}-${issue.line_number || issue.start_line || 0}-${issue.rule || index}-${index}`}
                    className="border-b border-[var(--border-subtle)]/70 transition-colors hover:bg-[var(--bg-canvas)]"
                  >
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px]">
                      {(issue.file_path || issue.file) ? (
                        <button
                          type="button"
                          onClick={() =>
                            navigate("/graph", {
                              state: { repoId, focusFile: issue.file_path || issue.file },
                            })
                          }
                          title="Inspect file in Knowledge Graph"
                          className="cursor-pointer text-left font-mono text-[11px] text-[var(--accent-primary)] hover:underline underline-offset-2"
                        >
                          {issue.file_path || issue.file}
                        </button>
                      ) : (
                        <span className="text-[var(--text-primary)]">-</span>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] text-[var(--text-muted)] tabular-nums">
                      {issue.line_number || issue.start_line || "-"}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5">
                      <div className="flex flex-wrap items-center gap-1">
                        <Badge>{issue.source === "static_analysis" ? "Static" : "AI"}</Badge>
                        {issue.verification_status === "verified" && (
                          <Badge tone="accent">Verified</Badge>
                        )}
                        {issue.verification_status === "potential" && (
                          <Badge>Potential</Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 font-medium text-[var(--text-primary)]">
                      {issue.title || issue.rule || "-"}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-[var(--text-secondary)]">
                      {issue.owasp_category || issue.category || "-"}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5">
                      <SeverityBadge severity={issue.severity} />
                    </td>
                    <td className="max-w-xs px-3 py-2.5 text-[var(--text-secondary)]">
                      {renderLongText(issue.description, "Issue Description")}
                    </td>
                    <td className="max-w-xs px-3 py-2.5 text-[var(--text-secondary)]">
                      {renderLongText(issue.recommendation, "Recommendation")}
                    </td>
                    <td className="px-3 py-2.5">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          openModal(
                            `${issue.file_path || issue.file || "File"} (Line ${issue.line_number || issue.start_line || "-"})`,
                            [
                              issue.code || "",
                              issue.suggested_fix ? `\n// Suggested Fix:\n${issue.suggested_fix}` : "",
                            ]
                              .filter(Boolean)
                              .join("\n") || "No code snippet available.",
                            issue.patch || "",
                            issue.file_path || issue.file || "fix"
                          )
                        }
                      >
                        View
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {filteredIssues.length === 0 && (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              No findings match this filter.
            </div>
          )}
        </Card>

        {recommendations.length > 0 && (
          <Card className="p-4">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Key Recommendations
            </h2>
            <ul className="list-disc space-y-1 pl-4 text-xs text-[var(--text-secondary)]">
              {recommendations.map((rec, idx) => (
                <li key={idx}>{rec}</li>
              ))}
            </ul>
          </Card>
        )}
      </div>

      {/* Modal */}
      {modalContent && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="report-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4 backdrop-blur-[2px]"
          onClick={(e) => {
            if (e.target === e.currentTarget) closeModal();
          }}
        >
          <Card className="w-full max-w-2xl max-h-[82vh] overflow-hidden shadow-[var(--shadow-modal)]">
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
              <h2 id="report-modal-title" className="truncate font-mono text-xs font-semibold text-[var(--text-primary)]">
                {modalTitle}
              </h2>
              <button
                type="button"
                aria-label="Close modal"
                onClick={closeModal}
                className="rounded px-1.5 py-0.5 text-base text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                ×
              </button>
            </div>
            <div className="max-h-[62vh] space-y-3 overflow-y-auto p-4">
              <pre className="overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5 font-mono text-xs text-[var(--text-primary)]">
                {modalContent}
              </pre>
              {modalPatch && (
                <div>
                  <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                    Auto-Fix Unified Diff (.patch)
                  </div>
                  <pre className="overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5 font-mono text-xs text-[var(--accent-primary)]">
                    {modalPatch}
                  </pre>
                </div>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-end gap-2 border-t border-[var(--border-subtle)] px-4 py-3">
              {modalPatch && (
                <>
                  <Button size="sm" variant="secondary" onClick={handleCopyPatch}>
                    {copiedPatch ? "Copied" : "Copy Patch"}
                  </Button>
                  <Button size="sm" variant="secondary" onClick={handleDownloadPatch}>
                    Download .patch
                  </Button>
                </>
              )}
              <Button size="sm" onClick={closeModal}>
                Close
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

export default Report;
