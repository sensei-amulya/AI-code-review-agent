import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";

const SEVERITY_ITEMS = [
  { key: "critical", label: "Critical" },
  { key: "high", label: "High" },
  { key: "medium", label: "Medium" },
  { key: "low", label: "Low" },
  { key: "informational", label: "Informational" },
];

async function parseJsonSafe(res) {
  try {
    return await res.json();
  } catch {
    return null;
  }
}

function unwrapReview(raw) {
  if (!raw || typeof raw !== "object") return {};
  if (raw.review && typeof raw.review === "object") return raw.review;
  return raw;
}

function formatTimestamp(ts) {
  if (!ts) return "Unknown date";
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return String(ts);
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function getSeverityBadgeClass(severity) {
  const normalized = String(severity || "").toLowerCase();
  if (normalized === "critical") {
    return "border-slate-900 bg-slate-900 text-white";
  }
  if (normalized === "high") {
    return "border-slate-300 bg-slate-200 text-slate-900";
  }
  if (normalized === "medium") {
    return "border-slate-200 bg-slate-100 text-slate-700";
  }
  return "border-slate-200 bg-white text-slate-500";
}

export default function History() {
  const navigate = useNavigate();

  const [history, setHistory] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoadingId, setDetailLoadingId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [clearing, setClearing] = useState(false);
  const [error, setError] = useState(null);
  const [showRawJson, setShowRawJson] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function fetchHistory() {
      try {
        const res = await fetch(`${API_URL}/history`);
        const data = await parseJsonSafe(res);

        if (!res.ok || data?.success === false) {
          throw new Error(
            data?.message || data?.error || `Failed to load history (${res.status})`
          );
        }

        if (!cancelled) {
          setHistory(Array.isArray(data?.history) ? data.history : []);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load review history.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    fetchHistory();

    return () => {
      cancelled = true;
    };
  }, []);

  const refreshHistory = async () => {
    setError(null);
    try {
      const res = await fetch(`${API_URL}/history`);
      const data = await parseJsonSafe(res);

      if (!res.ok || data?.success === false) {
        throw new Error(
          data?.message || data?.error || `Failed to load history (${res.status})`
        );
      }

      setHistory(Array.isArray(data?.history) ? data.history : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to refresh review history.");
    }
  };

  const openHistory = async (id) => {
    setError(null);
    setDetailLoadingId(id);
    setShowRawJson(false);

    try {
      const res = await fetch(`${API_URL}/history/${id}`);
      const data = await parseJsonSafe(res);

      if (!res.ok || data?.success === false || !data?.history) {
        throw new Error(
          data?.message || data?.error || `Failed to load review details (${res.status})`
        );
      }

      setSelected(data.history);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review details.");
    } finally {
      setDetailLoadingId(null);
    }
  };

  const deleteHistory = async (id) => {
    if (!window.confirm("Delete this review?")) return;

    setError(null);
    setDeletingId(id);

    try {
      const res = await fetch(`${API_URL}/history/${id}`, {
        method: "DELETE",
      });
      const data = await parseJsonSafe(res);

      if (!res.ok || data?.success === false) {
        throw new Error(
          data?.message || data?.error || `Failed to delete review (${res.status})`
        );
      }

      setSelected((prev) => (prev?.history_id === id ? null : prev));
      await refreshHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete review.");
    } finally {
      setDeletingId(null);
    }
  };

  const clearHistory = async () => {
    if (!window.confirm("Delete all history?")) return;

    setError(null);
    setClearing(true);

    try {
      const res = await fetch(`${API_URL}/history`, {
        method: "DELETE",
      });
      const data = await parseJsonSafe(res);

      if (!res.ok || data?.success === false) {
        throw new Error(
          data?.message || data?.error || `Failed to clear history (${res.status})`
        );
      }

      setHistory([]);
      setSelected(null);
      setShowRawJson(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear history.");
    } finally {
      setClearing(false);
    }
  };

  const handleOpenInReport = () => {
    if (!selected) return;

    const reviewData = selected.review?.review || selected.review || {};

    if (selected.repo_id) {
      localStorage.setItem("repo_id", selected.repo_id);
    } else {
      localStorage.removeItem("repo_id");
    }

    if (reviewData.language) {
      localStorage.setItem("language", reviewData.language);
    } else {
      localStorage.removeItem("language");
    }

    const repoName =
      typeof selected.repo_path === "string"
        ? selected.repo_path.trim().split(/[/\\]/).filter(Boolean).pop() || ""
        : "";

    if (repoName) {
      localStorage.setItem("repo_name", repoName);
    } else {
      localStorage.removeItem("repo_name");
    }

    navigate("/report", {
      state: {
        preloadedReview: reviewData,
        repoId: selected.repo_id,
        language: reviewData.language,
      },
    });
  };

  const isActionBusy =
    loading || clearing || deletingId !== null || detailLoadingId !== null;

  const reviewData = selected
    ? selected.review?.review || selected.review || {}
    : {};
  const summary =
    reviewData.summary && typeof reviewData.summary === "object"
      ? reviewData.summary
      : {};
  const issues = Array.isArray(reviewData.issues) ? reviewData.issues : [];
  const topFindings = issues.slice(0, 5);

  return (
    <div className="min-h-[calc(100vh-49px)] bg-slate-50 py-4 px-4 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-3">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900">
              Review History
            </h1>
            <p className="text-xs text-slate-500">
              {loading
                ? "Loading saved code reviews..."
                : `${history.length} saved ${history.length === 1 ? "review" : "reviews"}`}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={refreshHistory}
              disabled={isActionBusy}
              className="cursor-pointer rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Refresh
            </button>

            <button
              type="button"
              onClick={clearHistory}
              disabled={loading || clearing || deletingId !== null || history.length === 0}
              className="cursor-pointer rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {clearing ? "Clearing..." : "Clear All"}
            </button>
          </div>
        </div>

        {/* Inline Error Banner */}
        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-xs text-slate-700"
          >
            <span>{error}</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={refreshHistory}
                className="cursor-pointer rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-100"
              >
                Retry
              </button>
              <button
                type="button"
                onClick={() => setError(null)}
                className="cursor-pointer text-[11px] font-medium text-slate-500 hover:text-slate-900"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {/* Loading State */}
        {loading ? (
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center">
            <p className="text-xs font-medium text-slate-600">
              Loading review history...
            </p>
          </div>
        ) : history.length === 0 ? (
          /* Empty State */
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center">
            <h2 className="text-sm font-medium text-slate-900">
              No Review History Found
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Upload a repository and run an analysis to see past reviews here.
            </p>
            <div className="mt-4">
              <Link
                to="/upload"
                className="inline-flex items-center rounded-md bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
              >
                Upload Repository
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid items-start gap-4 lg:grid-cols-12">
            {/* History List */}
            <div className="space-y-2.5 lg:col-span-5">
              {history.map((item) => {
                const isSelected = selected?.history_id === item.history_id;
                const itemReview = unwrapReview(item.review);
                const itemIssues = Array.isArray(itemReview.issues)
                  ? itemReview.issues
                  : [];

                return (
                  <div
                    key={item.history_id}
                    className={`rounded-lg border bg-white p-4 transition-colors duration-150 ${
                      isSelected
                        ? "border-slate-400 bg-slate-50/70"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="text-sm font-medium text-slate-900">
                        {item.query || "Code Review"}
                      </h2>
                      {itemReview.language && (
                        <span className="shrink-0 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-600">
                          {itemReview.language}
                        </span>
                      )}
                    </div>

                    <div className="mt-2 space-y-1 text-xs text-slate-500">
                      <p className="truncate">
                        <span className="font-medium text-slate-700">Repository:</span>{" "}
                        <span className="font-mono text-[11px] text-slate-600">
                          {item.repo_id || "—"}
                        </span>
                      </p>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p>
                          <span className="font-medium text-slate-700">Created:</span>{" "}
                          {formatTimestamp(item.created_at)}
                        </p>
                        {itemReview.issues && (
                          <span className="tabular-nums text-[11px] text-slate-500">
                            {itemIssues.length}{" "}
                            {itemIssues.length === 1 ? "finding" : "findings"}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="mt-3 flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => openHistory(item.history_id)}
                        disabled={detailLoadingId === item.history_id || deletingId === item.history_id}
                        className="flex-1 cursor-pointer rounded-md bg-slate-900 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {detailLoadingId === item.history_id
                          ? "Loading..."
                          : isSelected
                          ? "Selected"
                          : "View Review"}
                      </button>

                      <button
                        type="button"
                        onClick={() => deleteHistory(item.history_id)}
                        disabled={deletingId === item.history_id || clearing}
                        className="cursor-pointer rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {deletingId === item.history_id ? "Deleting..." : "Delete"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Review Details Panel */}
            <div className="lg:col-span-7">
              {selected ? (
                <div className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5 space-y-4">
                  {/* Details Header */}
                  <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-3">
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold text-slate-900">
                          {selected.query || "Review Details"}
                        </h2>
                        {reviewData.language && (
                          <span className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-600">
                            {reviewData.language}
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                        <span>
                          Repo:{" "}
                          <span className="font-mono text-[11px] text-slate-700">
                            {selected.repo_id || "—"}
                          </span>
                        </span>
                        <span>{formatTimestamp(selected.created_at)}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={handleOpenInReport}
                        className="cursor-pointer rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800"
                      >
                        Open in Report
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setSelected(null);
                          setShowRawJson(false);
                        }}
                        className="cursor-pointer rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                      >
                        Close
                      </button>
                    </div>
                  </div>

                  {/* Severity Summary Counts */}
                  <div>
                    <h3 className="mb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
                      Severity Summary
                    </h3>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                      {SEVERITY_ITEMS.map(({ key, label }) => {
                        const count = Number(summary[key] ?? 0);
                        return (
                          <div
                            key={key}
                            className="rounded-md border border-slate-200 bg-slate-50/60 px-3 py-2"
                          >
                            <div className="text-[11px] text-slate-500">{label}</div>
                            <div className="mt-0.5 text-base font-semibold tabular-nums text-slate-900">
                              {Number.isFinite(count) ? count : 0}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Overall Quality / Overview */}
                  {(reviewData.overall_quality || reviewData.overview) && (
                    <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50/50 p-3">
                      {reviewData.overall_quality && (
                        <div>
                          <h3 className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                            Overall Quality
                          </h3>
                          <p className="mt-1 text-xs leading-relaxed text-slate-700">
                            {reviewData.overall_quality}
                          </p>
                        </div>
                      )}
                      {reviewData.overview && (
                        <div>
                          <h3 className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                            Overview
                          </h3>
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">
                            {reviewData.overview}
                          </p>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Top Findings Preview */}
                  <div>
                    <div className="mb-2 flex items-center justify-between">
                      <h3 className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                        Top Findings
                      </h3>
                      <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium tabular-nums text-slate-600">
                        {issues.length} {issues.length === 1 ? "issue" : "issues"}
                      </span>
                    </div>

                    {topFindings.length === 0 ? (
                      <div className="rounded-md border border-slate-200 bg-slate-50/50 px-3 py-4 text-center text-xs text-slate-500">
                        No issues recorded in this review.
                      </div>
                    ) : (
                      <div className="divide-y divide-slate-100 rounded-md border border-slate-200">
                        {topFindings.map((issue, idx) => {
                          const filePath = issue?.file_path || issue?.file;
                          const line = issue?.line_number ?? issue?.start_line;
                          const location = filePath
                            ? line !== undefined && line !== null
                              ? `${filePath}:${line}`
                              : filePath
                            : null;

                          return (
                            <div
                              key={`${issue?.title || issue?.rule || "issue"}-${idx}`}
                              className="flex items-start justify-between gap-3 px-3 py-2.5"
                            >
                              <div className="min-w-0">
                                <p className="text-xs font-medium text-slate-900">
                                  {issue?.title || issue?.rule || "Untitled finding"}
                                </p>
                                {location && (
                                  <p className="mt-0.5 truncate font-mono text-[11px] text-slate-500">
                                    {location}
                                  </p>
                                )}
                              </div>
                              <span
                                className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium ${getSeverityBadgeClass(
                                  issue?.severity
                                )}`}
                              >
                                {issue?.severity || "Informational"}
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {issues.length > topFindings.length && (
                      <p className="mt-1.5 text-[11px] text-slate-500">
                        Showing {topFindings.length} of {issues.length} findings. Use{" "}
                        <span className="font-medium text-slate-700">Open in Report</span>{" "}
                        to inspect all findings.
                      </p>
                    )}
                  </div>

                  {/* Collapsible Raw JSON */}
                  <div className="border-t border-slate-200 pt-3">
                    <button
                      type="button"
                      aria-expanded={showRawJson}
                      onClick={() => setShowRawJson((prev) => !prev)}
                      className="cursor-pointer rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                    >
                      {showRawJson ? "Hide Raw JSON" : "Raw JSON"}
                    </button>

                    {showRawJson && (
                      <pre className="mt-2.5 max-h-80 overflow-auto rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-800 whitespace-pre-wrap">
                        {JSON.stringify(selected.review ?? {}, null, 2)}
                      </pre>
                    )}
                  </div>
                </div>
              ) : (
                <div className="rounded-lg border border-slate-200 bg-white p-8 text-center">
                  <p className="text-xs font-medium text-slate-700">
                    Select a review from the list
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Inspect severity counts, top findings, or open the full report.
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
