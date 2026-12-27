import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";
import { getAuthHeaders } from "../context/useAuth";
import { Badge, SeverityBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { IconArrowRight, IconHistory } from "../components/ui/Icons";
import { SkeletonBlock } from "../components/ui/Skeleton";

function formatShortId(id) {
  if (!id) return "Unknown";
  return id.length > 12 ? `${id.slice(0, 8)}...` : id;
}

export default function History() {
  const navigate = useNavigate();

  const [history, setHistory] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [error, setError] = useState(null);
  const [showRawJson, setShowRawJson] = useState(false);

  const loadHistoryList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/history`, { headers: getAuthHeaders() });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.success === false) {
        throw new Error(data.message || `Failed to load history (${res.status})`);
      }
      setHistory(Array.isArray(data.history) ? data.history : []);
    } catch (err) {
      setError(err?.message || "Unable to load review history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API_URL}/history`, { headers: getAuthHeaders() });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || data.success === false) {
          throw new Error(data.message || `Failed to load history (${res.status})`);
        }
        if (!cancelled) {
          setHistory(Array.isArray(data.history) ? data.history : []);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(err?.message || "Unable to load review history.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const openHistory = async (id) => {
    setDetailLoading(true);
    setError(null);
    setShowRawJson(false);
    try {
      const res = await fetch(`${API_URL}/history/${id}`);
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.success === false || !data.history) {
        throw new Error(data.message || `Failed to load review (${res.status})`);
      }
      setSelected(data.history);
    } catch (err) {
      setError(err?.message || "Unable to load review details.");
    } finally {
      setDetailLoading(false);
    }
  };

  const deleteHistory = async (id) => {
    if (!window.confirm("Delete this review?")) return;
    setMutating(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/history/${id}`, {
        method: "DELETE",
        headers: getAuthHeaders(),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.success === false) {
        throw new Error(data.message || `Failed to delete review (${res.status})`);
      }
      setHistory((prev) => prev.filter((item) => item.history_id !== id));
      if (selected?.history_id === id) setSelected(null);
    } catch (err) {
      setError(err?.message || "Unable to delete review.");
    } finally {
      setMutating(false);
    }
  };

  const clearAllHistory = async () => {
    if (!window.confirm("Delete all history?")) return;
    setMutating(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/history`, {
        method: "DELETE",
        headers: getAuthHeaders(),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.success === false) {
        throw new Error(data.message || `Failed to clear history (${res.status})`);
      }
      setHistory([]);
      setSelected(null);
    } catch (err) {
      setError(err?.message || "Unable to clear review history.");
    } finally {
      setMutating(false);
    }
  };

  const openSelectedInReport = () => {
    if (!selected) return;
    const reviewPayload = selected.review?.review || selected.review;
    if (!reviewPayload) return;

    if (selected.repo_id) localStorage.setItem("repo_id", selected.repo_id);
    if (reviewPayload.language) localStorage.setItem("language", reviewPayload.language);
    const repoName = reviewPayload.project_structure?.repository || reviewPayload.repository_name;
    if (repoName) localStorage.setItem("repo_name", repoName);

    navigate("/report", {
      state: {
        preloadedReview: reviewPayload,
        repoId: selected.repo_id,
        language: reviewPayload.language,
      },
    });
  };

  const selectedReview = selected?.review?.review || selected?.review || null;
  const selectedSummary = selectedReview?.summary || {};
  const selectedIssues = Array.isArray(selectedReview?.issues) ? selectedReview.issues : [];

  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-5 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)]">
              Review History
            </h1>
            <p className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {history.length} saved {history.length === 1 ? "review" : "reviews"}
            </p>
          </div>

          {history.length > 0 && (
            <Button variant="secondary" size="sm" onClick={clearAllHistory} disabled={mutating}>
              Clear All
            </Button>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-3.5 py-2.5 text-xs text-[var(--sev-critical-text)]"
          >
            <span>{error}</span>
            <Button variant="secondary" size="sm" onClick={loadHistoryList}>
              Retry
            </Button>
          </div>
        )}

        {loading ? (
          <div className="grid gap-3 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <Card key={i} className="p-4 space-y-2.5">
                <SkeletonBlock className="h-4 w-3/4" />
                <SkeletonBlock className="h-3 w-1/2" />
                <SkeletonBlock className="h-8 w-full" />
              </Card>
            ))}
          </div>
        ) : history.length === 0 ? (
          <EmptyState
            icon={<IconHistory className="h-5 w-5" />}
            title="No review history yet"
            description="Upload a repository and run an analysis to see past reviews here."
            actions={
              <Link to="/upload">
                <Button>Upload Repository</Button>
              </Link>
            }
          />
        ) : (
          <div className="grid items-start gap-4 lg:grid-cols-12">
            <div className={`space-y-2.5 ${selected ? "lg:col-span-5" : "lg:col-span-12"}`}>
              <div className={`grid gap-2.5 ${selected ? "grid-cols-1" : "md:grid-cols-2"}`}>
                {history.map((item) => {
                  const reviewObj = item.review?.review || item.review || {};
                  const itemLang = reviewObj.language;
                  const itemIssueCount = Array.isArray(reviewObj.issues)
                    ? reviewObj.issues.length
                    : null;
                  const isActive = selected?.history_id === item.history_id;

                  return (
                    <Card
                      key={item.history_id}
                      className={`p-4 transition-all ${
                        isActive ? "border-[var(--accent-primary)] ring-1 ring-[var(--accent-primary)]/20" : ""
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <h2 className="line-clamp-2 text-xs font-semibold text-[var(--text-primary)]">
                          {item.query || "Code review"}
                        </h2>
                        {itemLang && (
                          <Badge tone="accent" className="shrink-0 uppercase">
                            {itemLang}
                          </Badge>
                        )}
                      </div>

                      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-[var(--text-muted)]">
                        <span>{formatShortId(item.repo_id)}</span>
                        <span>· {item.created_at}</span>
                        {itemIssueCount !== null && <span>· {itemIssueCount} findings</span>}
                      </div>

                      <div className="mt-3 flex items-center gap-2">
                        <Button
                          size="sm"
                          onClick={() => openHistory(item.history_id)}
                          disabled={detailLoading || mutating}
                          className="flex-1"
                        >
                          {detailLoading && isActive ? "Loading..." : "View Details"}
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => deleteHistory(item.history_id)}
                          disabled={mutating}
                        >
                          Delete
                        </Button>
                      </div>
                    </Card>
                  );
                })}
              </div>
            </div>

            {selected && (
              <Card className="p-4 sm:p-5 lg:col-span-7 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
                  <div>
                    <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                      {selected.query || "Review Details"}
                    </h2>
                    <p className="mt-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                      {formatShortId(selected.repo_id)} · {selected.created_at}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {selectedReview && (
                      <Button size="sm" onClick={openSelectedInReport}>
                        Open in Report
                        <IconArrowRight />
                      </Button>
                    )}
                    <Button variant="secondary" size="sm" onClick={() => setSelected(null)}>
                      Close
                    </Button>
                  </div>
                </div>

                {selectedReview && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-5 gap-2">
                      {[
                        ["Critical", selectedSummary.critical ?? 0],
                        ["High", selectedSummary.high ?? 0],
                        ["Medium", selectedSummary.medium ?? 0],
                        ["Low", selectedSummary.low ?? 0],
                        ["Info", selectedSummary.informational ?? 0],
                      ].map(([label, val]) => (
                        <div
                          key={label}
                          className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-2 text-center"
                        >
                          <div className="text-[10px] text-[var(--text-muted)]">{label}</div>
                          <div className="font-mono text-sm font-semibold text-[var(--text-primary)] tabular-nums">
                            {val}
                          </div>
                        </div>
                      ))}
                    </div>

                    {selectedReview.overall_quality && (
                      <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-xs text-[var(--text-secondary)]">
                        <span className="font-semibold text-[var(--text-primary)]">Assessment: </span>
                        {selectedReview.overall_quality}
                      </div>
                    )}

                    {selectedIssues.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-semibold text-[var(--text-primary)]">
                          Top Findings ({selectedIssues.length})
                        </div>
                        <div className="max-h-60 space-y-1.5 overflow-y-auto pr-1">
                          {selectedIssues.slice(0, 10).map((issue, idx) => (
                            <div
                              key={idx}
                              className="flex items-start justify-between gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-2.5 text-xs"
                            >
                              <div className="min-w-0">
                                <div className="truncate font-medium text-[var(--text-primary)]">
                                  {issue.title || issue.rule || "Finding"}
                                </div>
                                <div className="truncate font-mono text-[11px] text-[var(--text-muted)]">
                                  {issue.file_path || issue.file || "-"}
                                  {issue.line_number ? `:${issue.line_number}` : ""}
                                </div>
                              </div>
                              <SeverityBadge severity={issue.severity} />
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                <div className="border-t border-[var(--border-subtle)] pt-3">
                  <button
                    type="button"
                    onClick={() => setShowRawJson((prev) => !prev)}
                    className="text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                  >
                    {showRawJson ? "Hide Raw JSON" : "Show Raw JSON"}
                  </button>
                  {showRawJson && (
                    <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3 font-mono text-[11px] text-[var(--text-primary)]">
                      {JSON.stringify(selected.review, null, 2)}
                    </pre>
                  )}
                </div>
              </Card>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
