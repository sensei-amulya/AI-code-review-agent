import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";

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

function getSeverityBadgeClass(severity) {
  const level = String(severity || "").toLowerCase();
  if (level === "critical") {
    return "border-slate-900 bg-slate-900 text-white";
  }
  if (level === "high") {
    return "border-slate-300 bg-slate-200 text-slate-900";
  }
  if (level === "medium") {
    return "border-slate-200 bg-slate-100 text-slate-700";
  }
  return "border-slate-200 bg-white text-slate-500";
}

function getRepoDisplayName(report, repoId) {
  const storedName =
    repoId && repoId === localStorage.getItem("repo_id")
      ? localStorage.getItem("repo_name")
      : "";
  if (storedName) return storedName;

  const repoPath = report?.project_structure?.repository;
  if (typeof repoPath === "string" && repoPath.trim()) {
    const parts = repoPath.replace(/\\/g, "/").split("/").filter(Boolean);
    if (parts.length > 0) return parts[parts.length - 1];
  }

  return repoId ? `repo-${repoId.slice(0, 8)}` : "";
}

function matchesSourceFilter(issue, filterId) {
  if (!issue || typeof issue !== "object") return false;
  if (filterId === "all") return true;
  if (filterId === "security") {
    return issue.category === "security" || Boolean(issue.owasp_category);
  }
  return issue.source === filterId;
}

function Report() {
  const location = useLocation();
  const navigate = useNavigate();

  const preloadedReview = location.state?.preloadedReview || null;
  const repoId = location.state?.repoId || localStorage.getItem("repo_id") || "";
  const language = location.state?.language || localStorage.getItem("language") || "";

  const [report, setReport] = useState(() => preloadedReview);
  const [isPreloaded, setIsPreloaded] = useState(() => Boolean(preloadedReview));
  const [prevPreloadedReview, setPrevPreloadedReview] = useState(preloadedReview);
  const [loading, setLoading] = useState(() => Boolean(!preloadedReview && repoId));
  const [error, setError] = useState(null);
  const [activeQuery, setActiveQuery] = useState(DEFAULT_QUERY);
  const [modalTitle, setModalTitle] = useState("");
  const [modalContent, setModalContent] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [customQuery, setCustomQuery] = useState("");

  if (preloadedReview !== prevPreloadedReview) {
    setPrevPreloadedReview(preloadedReview);
    setIsPreloaded(Boolean(preloadedReview));
    if (preloadedReview) {
      setReport(preloadedReview);
      setError(null);
      setLoading(false);
    }
  }

  const runReviewRequest = useCallback(
    async (queryText) => {
      if (!repoId) return null;

      const body = {
        repo_id: repoId,
        query: queryText || DEFAULT_QUERY,
      };
      if (typeof language === "string" && language.trim()) {
        body.language = language.trim();
      }

      const response = await fetch(`${API_URL}/review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
      });

      const data = await response.json().catch(() => null);

      if (!response.ok || data?.success === false) {
        throw new Error(
          data?.message || data?.error || `Failed to generate code review (HTTP ${response.status}).`
        );
      }

      if (!data?.review) {
        throw new Error("The server returned an empty review payload.");
      }

      return data.review;
    },
    [repoId, language]
  );

  const fetchReport = useCallback(
    async (queryText) => {
      const nextQuery = (queryText || DEFAULT_QUERY).trim();
      setIsPreloaded(false);
      setActiveQuery(nextQuery);
      setLoading(true);
      setError(null);

      try {
        const review = await runReviewRequest(nextQuery);
        if (review) {
          setReport(review);
        }
      } catch (err) {
        setError(err?.message || "Unable to complete code review.");
      } finally {
        setLoading(false);
      }
    },
    [runReviewRequest]
  );

  useEffect(() => {
    if (preloadedReview || !repoId) {
      return;
    }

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
        if (!cancelled) {
          setError(err?.message || "Unable to complete code review.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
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

  const openModal = (title, content) => {
    setModalTitle(title);
    setModalContent(content);
  };

  const closeModal = () => {
    setModalTitle("");
    setModalContent("");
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

  const renderLongText = (text, title) => {
    if (!text) return "-";
    if (text.length <= 100) return text;
    return (
      <>
        {text.substring(0, 100)}...
        <button
          type="button"
          onClick={() => openModal(title, text)}
          className="ml-1.5 cursor-pointer text-xs font-medium text-slate-900 underline decoration-slate-300 underline-offset-2 hover:decoration-slate-600"
        >
          Read more
        </button>
      </>
    );
  };

  if (loading && !report) {
    return (
      <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6">
        <div className="mx-auto flex min-h-[60vh] max-w-7xl items-center justify-center">
          <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-6 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <div className="mx-auto mb-3 h-5 w-5 animate-spin rounded-full border-2 border-slate-200 border-t-slate-900" />
            <p className="text-sm font-medium text-slate-900">
              Analyzing repository and generating report...
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Running static checks and graph-augmented AI review.
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (error && !report) {
    return (
      <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6">
        <div className="mx-auto flex min-h-[60vh] max-w-7xl items-center justify-center">
          <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-6 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <h1 className="text-sm font-semibold text-slate-900">Unable to load code review</h1>
            <p className="mt-1.5 text-xs text-slate-500">{error}</p>
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
              {repoId && (
                <button
                  type="button"
                  onClick={() => fetchReport(activeQuery)}
                  className="cursor-pointer rounded-md bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
                >
                  Retry
                </button>
              )}
              <Link
                to="/upload"
                className="rounded-md border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
              >
                Upload Repository
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6">
        <div className="mx-auto flex min-h-[60vh] max-w-7xl items-center justify-center">
          <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-6 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <h1 className="text-sm font-semibold text-slate-900">No repository selected</h1>
            <p className="mt-1.5 text-xs text-slate-500">
              Upload or clone a repository first, or open a saved review from History.
            </p>
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
              <Link
                to="/upload"
                className="rounded-md bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
              >
                Upload Repository
              </Link>
              <Link
                to="/history"
                className="rounded-md border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
              >
                View History
              </Link>
            </div>
          </div>
        </div>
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
  const filteredIssues = issues.filter((issue) => matchesSourceFilter(issue, sourceFilter));
  const repoDisplayName = getRepoDisplayName(report, repoId);
  const totalCodeFiles = report.project_structure?.total_code_files;

  const summaryStats = [
    { label: "Critical", val: summary.critical ?? 0 },
    { label: "High", val: summary.high ?? 0 },
    { label: "Medium", val: summary.medium ?? 0 },
    { label: "Low", val: summary.low ?? 0 },
    { label: "Informational", val: summary.informational ?? 0 },
  ];

  return (
    <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-3">
        {/* Header & Quick Actions */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base font-semibold tracking-tight text-slate-900">
                Code Review Report
              </h1>
              {repoDisplayName && (
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] text-slate-600">
                  {repoDisplayName}
                </span>
              )}
              {typeof totalCodeFiles === "number" && (
                <span className="text-xs text-slate-500 tabular-nums">
                  {totalCodeFiles} code {totalCodeFiles === 1 ? "file" : "files"}
                </span>
              )}
            </div>
            {report.overview && (
              <p className="mt-0.5 text-xs text-slate-500">{report.overview}</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {report.language && (
              <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 uppercase">
                {report.language}
              </span>
            )}
            {frameworks.map((fw, idx) => (
              <span
                key={`${fw}-${idx}`}
                className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600"
              >
                {fw}
              </span>
            ))}
            <button
              type="button"
              onClick={() => navigate("/graph", { state: repoId ? { repoId } : undefined })}
              className="cursor-pointer rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
            >
              View Graph
            </button>
            <button
              type="button"
              onClick={exportJson}
              className="cursor-pointer rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
            >
              Export JSON
            </button>
          </div>
        </div>

        {/* Inline Error Banner (when re-query fails with existing report) */}
        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-xs text-slate-700"
          >
            <span>{error}</span>
            {repoId && (
              <button
                type="button"
                onClick={() => fetchReport(activeQuery)}
                disabled={loading}
                className="cursor-pointer rounded border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-900 transition-colors duration-150 hover:bg-slate-100 disabled:opacity-50"
              >
                Retry
              </button>
            )}
          </div>
        )}

        {/* Subtle LLM Fallback Notice */}
        {report.llm_error && (
          <div className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs text-slate-600">
            <span className="font-medium text-slate-800">AI review notice: </span>
            <span>{String(report.llm_error)}</span>
          </div>
        )}

        {/* Interactive Focus Query Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          <div className="flex flex-wrap items-center gap-1.5">
            {REVIEW_PRESETS.map((preset) => {
              const isSelected = activeQuery === preset.query && !isPreloaded;
              return (
                <button
                  key={preset.label}
                  type="button"
                  disabled={loading || !repoId}
                  onClick={() => fetchReport(preset.query)}
                  className={`cursor-pointer rounded-md border px-2.5 py-1 text-xs font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${
                    isSelected
                      ? "border-slate-300 bg-slate-100 text-slate-900"
                      : "border-transparent bg-slate-50 text-slate-600 hover:border-slate-200 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (customQuery.trim() && repoId && !loading) {
                fetchReport(customQuery.trim());
              }
            }}
            className="flex min-w-[220px] max-w-md flex-1 items-center gap-1.5"
          >
            <input
              type="text"
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              disabled={loading || !repoId}
              placeholder="Ask a specific review question..."
              className="flex-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:outline-none disabled:bg-slate-50"
            />
            <button
              type="submit"
              disabled={loading || !repoId || !customQuery.trim()}
              className="cursor-pointer rounded-md bg-slate-900 px-3 py-1 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? "Running..." : "Run"}
            </button>
          </form>
        </div>

        {/* Overall Quality & Cross-File Context */}
        {(report.overall_quality ||
          crossFile.relationships?.length > 0 ||
          crossFile.related_files?.length > 0 ||
          staticToolEntries.length > 0) && (
          <div className="space-y-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs text-slate-700 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            {report.overall_quality && (
              <div>
                <span className="font-medium text-slate-900">Summary: </span>
                <span>{report.overall_quality}</span>
              </div>
            )}

            {(crossFile.relationships?.length > 0 || crossFile.related_files?.length > 0) && (
              <div className="text-slate-500">
                Graph-Augmented RAG inspected{" "}
                <span className="font-medium text-slate-700 tabular-nums">
                  {crossFile.relationships?.length || 0}
                </span>{" "}
                cross-file relationships
                {crossFile.related_files?.length > 0
                  ? ` across ${crossFile.related_files.join(", ")}`
                  : ""}
                .
              </div>
            )}

            {staticToolEntries.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                <span className="text-[11px] font-medium text-slate-500">Analyzers:</span>
                {staticToolEntries.map(([toolName, info]) => {
                  const statusLabel =
                    info && typeof info === "object" ? info.status || "unknown" : String(info);
                  return (
                    <span
                      key={toolName}
                      className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-600"
                    >
                      {toolName}: {statusLabel}
                    </span>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Minimal Neutral Severity Summary Strip */}
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {summaryStats.map((stat) => (
            <div
              key={stat.label}
              className="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
            >
              <div className="text-[11px] font-medium text-slate-500">{stat.label}</div>
              <div className="mt-0.5 text-xl font-semibold text-slate-900 tabular-nums">
                {stat.val}
              </div>
            </div>
          ))}
        </div>

        {/* Findings Table */}
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {SOURCE_TABS.map((tab) => {
                const count = issues.filter((issue) => matchesSourceFilter(issue, tab.id)).length;
                const active = sourceFilter === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setSourceFilter(tab.id)}
                    className={`cursor-pointer rounded-md border px-2.5 py-1 text-xs font-medium transition-colors duration-150 ${
                      active
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:text-slate-900"
                    }`}
                  >
                    <span>{tab.label}</span>
                    <span
                      className={`ml-1.5 tabular-nums ${
                        active ? "text-slate-300" : "text-slate-400"
                      }`}
                    >
                      {count}
                    </span>
                  </button>
                );
              })}
            </div>

            {loading && (
              <span className="text-xs text-slate-500">Refreshing review findings...</span>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="px-3 py-2 text-left font-medium">File</th>
                  <th className="px-3 py-2 text-left font-medium">Line</th>
                  <th className="px-3 py-2 text-left font-medium">Source</th>
                  <th className="px-3 py-2 text-left font-medium">Rule / Title</th>
                  <th className="px-3 py-2 text-left font-medium">Category</th>
                  <th className="px-3 py-2 text-left font-medium">Severity</th>
                  <th className="px-3 py-2 text-left font-medium">Description</th>
                  <th className="px-3 py-2 text-left font-medium">Recommendation</th>
                  <th className="px-3 py-2 text-left font-medium">Code</th>
                </tr>
              </thead>
              <tbody>
                {filteredIssues.map((issue, index) => {
                  const fileLabel = issue.file_path || issue.file || "-";
                  const lineLabel = issue.line_number || issue.start_line || "-";
                  const severityLabel = issue.severity || "Informational";

                  return (
                    <tr
                      key={`${fileLabel}-${lineLabel}-${issue.title || issue.rule || "issue"}-${index}`}
                      className="border-b border-slate-100 transition-colors hover:bg-slate-50/80"
                    >
                      <td className="whitespace-nowrap px-3 py-2.5 font-mono text-slate-800">
                        {fileLabel}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5 text-slate-600 tabular-nums">
                        {lineLabel}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5">
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700">
                          {issue.source === "static_analysis" ? "Static" : "AI"}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 font-medium text-slate-900">
                        {issue.title || issue.rule || "Issue"}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5 text-slate-600">
                        {issue.owasp_category || issue.category || "-"}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5">
                        <span
                          className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${getSeverityBadgeClass(
                            severityLabel
                          )}`}
                        >
                          {severityLabel}
                        </span>
                      </td>
                      <td className="max-w-xs px-3 py-2.5 text-slate-600">
                        {renderLongText(issue.description, "Issue Description")}
                      </td>
                      <td className="max-w-xs px-3 py-2.5 text-slate-600">
                        {renderLongText(issue.recommendation, "Recommendation")}
                      </td>
                      <td className="px-3 py-2.5">
                        <button
                          type="button"
                          onClick={() =>
                            openModal(
                              `${fileLabel} (Line ${lineLabel})`,
                              [
                                issue.code || "",
                                issue.suggested_fix
                                  ? `\n// Suggested Fix:\n${issue.suggested_fix}`
                                  : "",
                              ]
                                .filter(Boolean)
                                .join("\n") || "No code snippet available."
                            )
                          }
                          className="cursor-pointer whitespace-nowrap rounded-md border border-slate-200 bg-white px-2.5 py-1 text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                        >
                          View Code
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {filteredIssues.length === 0 && (
            <div className="py-8 text-center text-xs text-slate-500">
              No findings match this filter.
            </div>
          )}
        </div>

        {/* Recommendations Panel */}
        {recommendations.length > 0 && (
          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <h2 className="text-xs font-semibold tracking-tight text-slate-900">
              Recommendations
            </h2>
            <ul className="mt-2 space-y-1.5 text-xs text-slate-700">
              {recommendations.map((rec, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-slate-400" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Detail / Code Modal */}
      {modalContent && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="report-modal-title"
          onClick={(e) => {
            if (e.target === e.currentTarget) closeModal();
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/25 p-4 backdrop-blur-[1px]"
        >
          <div className="max-h-[80vh] w-full max-w-2xl overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <h2 id="report-modal-title" className="text-sm font-semibold text-slate-900">
                {modalTitle}
              </h2>
              <button
                type="button"
                onClick={closeModal}
                aria-label="Close modal"
                className="cursor-pointer rounded px-1.5 py-0.5 text-base leading-none text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-900"
              >
                ×
              </button>
            </div>
            <div className="max-h-[60vh] overflow-y-auto p-4">
              <pre className="overflow-auto whitespace-pre-wrap rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-900">
                {modalContent}
              </pre>
            </div>
            <div className="flex justify-end border-t border-slate-200 px-4 py-3">
              <button
                type="button"
                onClick={closeModal}
                className="cursor-pointer rounded-md bg-slate-900 px-4 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Report;
