import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";
import { getAuthHeaders, useAuth } from "../context/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { IconArrowRight, IconCheck, IconGraph, IconShield, IconUpload } from "../components/ui/Icons";

const LANGUAGES = [
  { id: "python", name: "Python", subtitle: "Django, Flask, FastAPI", badge: "PY" },
  { id: "javascript", name: "JavaScript", subtitle: "Node.js, Express, React", badge: "JS" },
  { id: "typescript", name: "TypeScript", subtitle: "Node.js, React, Next.js", badge: "TS" },
  { id: "csharp", name: "C# (.NET)", subtitle: "ASP.NET Core, Blazor, EF", badge: "C#" },
];

function UploadRepository() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const { user, usage, refreshSession } = useAuth();

  const [githubUrl, setGithubUrl] = useState("");
  const [file, setFile] = useState(null);
  const [language, setLanguage] = useState("");
  const [validationError, setValidationError] = useState("");
  const [authActionNeeded, setAuthActionNeeded] = useState(null);
  const [loading, setLoading] = useState(false);
  const [jobProgress, setJobProgress] = useState(null);
  const [uploadedRepo, setUploadedRepo] = useState(null);

  const previousRepoId = localStorage.getItem("repo_id");
  const previousLang = localStorage.getItem("language");
  const previousRepoName = localStorage.getItem("repo_name");

  const handleGithubUrlChange = (e) => {
    const value = e.target.value;
    setGithubUrl(value);
    if (validationError) setValidationError("");
    if (value.trim() !== "") {
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files?.[0] || null;
    setFile(selectedFile);
    if (validationError) setValidationError("");
    if (selectedFile) setGithubUrl("");
  };

  const handleResetToForm = () => {
    setUploadedRepo(null);
    setValidationError("");
    setGithubUrl("");
    setFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleUpload = async (e) => {
    if (e) e.preventDefault();
    setValidationError("");
    setAuthActionNeeded(null);
    setUploadedRepo(null);

    const trimmedUrl = githubUrl.trim();
    if (!language) {
      setValidationError("Please select a programming language before continuing.");
      return;
    }
    if (trimmedUrl === "" && !file) {
      setValidationError("Please enter a GitHub repository URL or select a ZIP file.");
      return;
    }

    setLoading(true);
    setJobProgress({ progress: 5, message: "Queuing analysis job..." });
    try {
      let response;
      if (trimmedUrl !== "") {
        response = await fetch(`${API_URL}/clone`, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...getAuthHeaders() },
          body: JSON.stringify({ repo_url: trimmedUrl, language, async: true }),
        });
      } else {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("language", language);
        formData.append("async", "true");
        response = await fetch(`${API_URL}/upload`, { method: "POST", headers: getAuthHeaders(), body: formData });
      }

      let data = await response.json().catch(() => ({}));

      if (response.status === 202 && data.job_id) {
        while (true) {
          await new Promise((resolve) => setTimeout(resolve, 800));
          const jobRes = await fetch(`${API_URL}/jobs/${data.job_id}`);
          const jobPayload = await jobRes.json().catch(() => ({}));
          const job = jobPayload.job;
          if (!job) {
            setValidationError("Failed to read analysis job status.");
            return;
          }
          setJobProgress({ progress: job.progress ?? 10, message: job.message || "Processing..." });
          if (job.status === "completed") {
            data = job.result || {};
            break;
          }
          if (job.status === "failed") {
            setValidationError(job.error || job.message || "Analysis job failed.");
            return;
          }
        }
      } else if (!response.ok || data.success === false || !data.repo_id) {
        if (response.status === 401) setAuthActionNeeded("signin");
        else if (response.status === 402) setAuthActionNeeded("upgrade");
        setValidationError(data.message || data.error || "Operation failed.");
        return;
      }

      if (!data.repo_id) {
        setValidationError(data.message || data.error || "Operation failed.");
        return;
      }

      const resolvedLanguage = data.language || language;
      const resolvedName = data.repository_name || file?.name || "";

      localStorage.setItem("repo_id", data.repo_id);
      localStorage.setItem("language", resolvedLanguage);
      localStorage.setItem("repo_name", resolvedName);

      setUploadedRepo({
        repo_id: data.repo_id,
        repository_name: resolvedName,
        language: resolvedLanguage,
        frameworks: Array.isArray(data.frameworks) ? data.frameworks : [],
        total_code_files: data.total_code_files,
        total_chunks: data.total_chunks,
        cached: data.cached,
        message: data.message || "Repository processed and indexed.",
      });
      refreshSession();
    } catch (error) {
      console.error(error);
      setValidationError("Operation failed. Please check that the backend server is running.");
    } finally {
      setLoading(false);
      setJobProgress(null);
    }
  };

  const isCloning = githubUrl.trim() !== "";

  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-8 sm:px-6">
      <div className="mx-auto w-full max-w-xl">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[var(--text-primary)]">
              Ingest Repository
            </h1>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Clone a public GitHub repository or upload a ZIP archive for structural parsing and security analysis.
            </p>
          </div>
          {user && (
            <Link
              to="/pricing"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent-primary)]"
            >
              <span className="font-semibold uppercase text-[var(--text-primary)]">
                {user.plan_details?.name || user.plan}
              </span>
              <span className="font-mono">
                {usage?.reviews_used ?? 0}/{user.plan_details?.reviews_per_month ?? 5} reviews
              </span>
            </Link>
          )}
        </div>

        <Card className="p-5 sm:p-6">
          {uploadedRepo ? (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent-primary)]">
                    <IconCheck className="h-4 w-4" />
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                      Indexed &amp; Ready
                    </h2>
                    <p className="text-xs text-[var(--text-secondary)]">{uploadedRepo.message}</p>
                  </div>
                </div>
                <Badge tone="accent" className="uppercase">
                  {uploadedRepo.language}
                </Badge>
              </div>

              <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[var(--text-primary)]">
                    {uploadedRepo.repository_name || uploadedRepo.repo_id.slice(0, 8)}
                  </span>
                  <span className="font-mono text-[11px] text-[var(--text-muted)]">
                    {uploadedRepo.repo_id.slice(0, 12)}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
                  {typeof uploadedRepo.total_code_files === "number" && (
                    <span>{uploadedRepo.total_code_files} source files</span>
                  )}
                  {typeof uploadedRepo.total_chunks === "number" && (
                    <span>· {uploadedRepo.total_chunks} chunks</span>
                  )}
                  {uploadedRepo.cached && <Badge tone="low">Cached SHA</Badge>}
                  {uploadedRepo.frameworks.map((fw) => (
                    <Badge key={fw}>{fw}</Badge>
                  ))}
                </div>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                <Button onClick={() => navigate("/report")} className="w-full">
                  <IconShield className="h-4 w-4" />
                  Analyze Repository
                </Button>
                <Button variant="secondary" onClick={() => navigate("/graph")} className="w-full">
                  <IconGraph className="h-4 w-4" />
                  View Knowledge Graph
                </Button>
              </div>

              <div className="border-t border-[var(--border-subtle)] pt-3 text-center">
                <button
                  type="button"
                  onClick={handleResetToForm}
                  className="text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  Upload another repository
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleUpload} noValidate className="space-y-4">
              <div>
                <label
                  htmlFor="github-url"
                  className="mb-1.5 block text-xs font-semibold text-[var(--text-primary)]"
                >
                  GitHub Repository URL
                </label>
                <input
                  id="github-url"
                  type="url"
                  placeholder="https://github.com/owner/repo or .../pull/123"
                  value={githubUrl}
                  onChange={handleGithubUrlChange}
                  disabled={loading}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-primary)] focus:outline-none disabled:opacity-60"
                />
              </div>

              <div className="flex items-center gap-3">
                <div className="flex-1 border-t border-[var(--border-subtle)]" />
                <span className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                  OR
                </span>
                <div className="flex-1 border-t border-[var(--border-subtle)]" />
              </div>

              <div>
                <label
                  htmlFor="zip-upload"
                  className="mb-1.5 block text-xs font-semibold text-[var(--text-primary)]"
                >
                  ZIP Archive
                </label>
                <input
                  id="zip-upload"
                  ref={fileInputRef}
                  type="file"
                  accept=".zip"
                  onChange={handleFileChange}
                  disabled={loading}
                  className="w-full cursor-pointer rounded-lg border border-dashed border-[var(--border-strong)] bg-[var(--bg-canvas)] p-2.5 text-xs text-[var(--text-secondary)] file:mr-3 file:cursor-pointer file:rounded-md file:border file:border-[var(--border-subtle)] file:bg-[var(--bg-surface)] file:px-3 file:py-1 file:text-xs file:font-medium file:text-[var(--text-primary)] hover:file:bg-[var(--bg-subtle)] disabled:opacity-60"
                />
                {file && (
                  <p className="mt-1.5 text-[11px] text-[var(--accent-primary)]">
                    Selected: {file.name}
                  </p>
                )}
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    Programming Language <span className="text-[var(--accent-primary)]">*</span>
                  </span>
                  <span className="text-[11px] text-[var(--text-muted)]">Required</span>
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {LANGUAGES.map((lang) => {
                    const isSelected = language === lang.id;
                    return (
                      <button
                        key={lang.id}
                        type="button"
                        onClick={() => {
                          setLanguage(lang.id);
                          setValidationError("");
                        }}
                        disabled={loading}
                        aria-pressed={isSelected}
                        className={`flex items-center gap-3 rounded-lg border p-2.5 text-left transition-all duration-150 cursor-pointer ${
                          isSelected
                            ? "border-[var(--accent-primary)] bg-[var(--accent-tint)]"
                            : "border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-[var(--border-strong)]"
                        }`}
                      >
                        <span
                          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-md border font-mono text-[11px] font-semibold ${
                            isSelected
                              ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                              : "border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
                          }`}
                        >
                          {lang.badge}
                        </span>
                        <div className="min-w-0">
                          <div className="text-xs font-semibold text-[var(--text-primary)]">
                            {lang.name}
                          </div>
                          <div className="truncate text-[11px] text-[var(--text-muted)]">
                            {lang.subtitle}
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {validationError && (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-3 py-2 text-xs text-[var(--sev-critical-text)]"
                >
                  <span>{validationError}</span>
                  {authActionNeeded && (
                    <Link to="/pricing">
                      <Button size="sm" variant="secondary">
                        {authActionNeeded === "signin" ? "Sign In" : "Upgrade Plan"}
                      </Button>
                    </Link>
                  )}
                </div>
              )}

              <Button type="submit" disabled={loading} className="w-full" size="lg">
                <IconUpload className="h-4 w-4" />
                {loading
                  ? isCloning
                    ? "Cloning & indexing repository..."
                    : "Uploading & indexing repository..."
                  : "Upload & Index Repository"}
              </Button>

              {loading && jobProgress && (
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5">
                  <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                    <span>{jobProgress.message}</span>
                    <span className="font-mono font-medium tabular-nums">
                      {jobProgress.progress}%
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-subtle)]">
                    <div
                      className="h-full bg-[var(--accent-primary)] transition-all duration-300"
                      style={{ width: `${jobProgress.progress}%` }}
                    />
                  </div>
                </div>
              )}

              {previousRepoId && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-3.5">
                  <div className="min-w-0 truncate text-xs text-[var(--text-muted)]">
                    Recent:{" "}
                    <span className="font-medium text-[var(--text-primary)]">
                      {previousRepoName || previousRepoId.slice(0, 8)}
                    </span>
                    {previousLang ? ` (${previousLang.toUpperCase()})` : ""}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button variant="secondary" size="sm" onClick={() => navigate("/report")}>
                      Open Report
                      <IconArrowRight />
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => navigate("/graph")}>
                      Open Graph
                    </Button>
                  </div>
                </div>
              )}
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}

export default UploadRepository;
