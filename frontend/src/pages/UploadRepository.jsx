import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";

const LANGUAGES = [
  {
    id: "python",
    name: "Python",
    subtitle: "Django, Flask, FastAPI",
    badge: "PY",
  },
  {
    id: "javascript",
    name: "JavaScript",
    subtitle: "Node.js, Express, React",
    badge: "JS",
  },
  {
    id: "typescript",
    name: "TypeScript",
    subtitle: "Node.js, React, Next.js",
    badge: "TS",
  },
  {
    id: "csharp",
    name: "C# (.NET)",
    subtitle: "ASP.NET Core, Blazor, EF",
    badge: "C#",
  },
];

function UploadRepository() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [githubUrl, setGithubUrl] = useState("");
  const [file, setFile] = useState(null);
  const [language, setLanguage] = useState("");
  const [validationError, setValidationError] = useState("");
  const [loading, setLoading] = useState(false);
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
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files?.[0] || null;
    setFile(selectedFile);
    if (validationError) setValidationError("");
    if (selectedFile) {
      setGithubUrl("");
    }
  };

  const handleResetToForm = () => {
    setUploadedRepo(null);
    setValidationError("");
    setGithubUrl("");
    setFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleUpload = async (e) => {
    if (e) e.preventDefault();
    setValidationError("");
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
    try {
      let response;

      if (trimmedUrl !== "") {
        response = await fetch(`${API_URL}/clone`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            repo_url: trimmedUrl,
            language,
          }),
        });
      } else {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("language", language);

        response = await fetch(`${API_URL}/upload`, {
          method: "POST",
          body: formData,
        });
      }

      const data = await response.json().catch(() => ({}));

      if (!response.ok || data.success === false || !data.repo_id) {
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
        message: data.message || "Repository processed and indexed.",
      });
    } catch (error) {
      console.error(error);
      setValidationError(
        "Operation failed. Please check that the backend server is running."
      );
    } finally {
      setLoading(false);
    }
  };

  const isCloning = githubUrl.trim() !== "";

  return (
    <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6">
      <div className="mx-auto w-full max-w-xl rounded-lg border border-slate-200 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)] sm:p-5">
        {uploadedRepo ? (
          <div>
            <div className="flex items-start justify-between gap-3 border-b border-slate-200 pb-3">
              <div className="min-w-0">
                <span className="inline-flex items-center rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  Indexed &amp; Ready
                </span>
                <h1 className="mt-1.5 truncate text-base font-semibold text-slate-900">
                  {uploadedRepo.repository_name ||
                    `Repository ${uploadedRepo.repo_id.slice(0, 8)}`}
                </h1>
                <p className="mt-0.5 text-xs text-slate-500">
                  {uploadedRepo.message}
                </p>
              </div>
              <button
                type="button"
                onClick={handleResetToForm}
                className="shrink-0 cursor-pointer text-xs font-medium text-slate-500 transition-colors duration-150 hover:text-slate-900"
              >
                Upload another repository
              </button>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
              <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium uppercase text-slate-800">
                {uploadedRepo.language}
              </span>
              {uploadedRepo.frameworks.map((fw) => (
                <span
                  key={fw}
                  className="rounded border border-slate-200 bg-white px-2 py-0.5 text-slate-600"
                >
                  {fw}
                </span>
              ))}
              {typeof uploadedRepo.total_code_files === "number" && (
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 tabular-nums text-slate-600">
                  {uploadedRepo.total_code_files} code{" "}
                  {uploadedRepo.total_code_files === 1 ? "file" : "files"}
                </span>
              )}
              {typeof uploadedRepo.total_chunks === "number" && (
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 tabular-nums text-slate-600">
                  {uploadedRepo.total_chunks} chunks
                </span>
              )}
              <span className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] text-slate-500">
                {uploadedRepo.repo_id.slice(0, 8)}
              </span>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                type="button"
                onClick={() =>
                  navigate("/report", {
                    state: {
                      repoId: uploadedRepo.repo_id,
                      language: uploadedRepo.language,
                      autoAnalyze: true,
                    },
                  })
                }
                className="w-full cursor-pointer rounded-md bg-slate-900 px-3.5 py-2.5 text-sm font-medium text-white transition-colors duration-150 hover:bg-slate-800"
              >
                Analyze Repository
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate("/graph", {
                    state: {
                      repoId: uploadedRepo.repo_id,
                    },
                  })
                }
                className="w-full cursor-pointer rounded-md border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-slate-800 transition-colors duration-150 hover:border-slate-400 hover:bg-slate-50"
              >
                View Knowledge Graph
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleUpload} noValidate>
            <div>
              <h1 className="text-base font-semibold text-slate-900">
                Upload Repository
              </h1>
              <p className="mt-0.5 text-xs text-slate-500">
                Clone a GitHub repository or upload a ZIP archive to index and review.
              </p>
            </div>

            <div className="mt-4 space-y-3">
              <div>
                <label
                  htmlFor="github-url"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  GitHub Repository URL
                </label>
                <input
                  id="github-url"
                  type="text"
                  placeholder="https://github.com/username/repository"
                  value={githubUrl}
                  onChange={handleGithubUrlChange}
                  disabled={loading}
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition-colors duration-150 focus:border-slate-400 focus:outline-none disabled:bg-slate-50 disabled:text-slate-400"
                />
              </div>

              <div className="flex items-center gap-3">
                <div className="flex-1 border-t border-slate-200" />
                <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
                  or
                </span>
                <div className="flex-1 border-t border-slate-200" />
              </div>

              <div>
                <label
                  htmlFor="zip-upload"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  Upload ZIP Archive
                </label>
                <input
                  id="zip-upload"
                  ref={fileInputRef}
                  type="file"
                  accept=".zip"
                  onChange={handleFileChange}
                  disabled={loading}
                  className="w-full cursor-pointer rounded-md border border-dashed border-slate-300 bg-slate-50/50 p-2 text-xs text-slate-600 transition-colors duration-150 hover:border-slate-400 file:mr-3 file:cursor-pointer file:rounded file:border file:border-slate-300 file:bg-white file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                />
                {file && (
                  <p className="mt-1 truncate text-xs text-slate-600">
                    Selected: <span className="font-medium text-slate-800">{file.name}</span>
                  </p>
                )}
              </div>

              <div>
                <span className="mb-1.5 block text-xs font-medium text-slate-700">
                  Programming Language <span className="text-slate-500">*</span>
                </span>

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {LANGUAGES.map((lang) => {
                    const isSelected = language === lang.id;
                    return (
                      <button
                        key={lang.id}
                        type="button"
                        disabled={loading}
                        onClick={() => {
                          setLanguage(lang.id);
                          if (validationError) setValidationError("");
                        }}
                        aria-pressed={isSelected}
                        className={`flex cursor-pointer items-center gap-2.5 rounded-md border p-2.5 text-left transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60 ${
                          isSelected
                            ? "border-slate-900 bg-slate-50"
                            : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/60"
                        }`}
                      >
                        <span
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded border font-mono text-[11px] font-semibold ${
                            isSelected
                              ? "border-slate-900 bg-slate-900 text-white"
                              : "border-slate-200 bg-slate-50 text-slate-700"
                          }`}
                        >
                          {lang.badge}
                        </span>
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-slate-900">
                            {lang.name}
                          </div>
                          <div className="truncate text-xs text-slate-500">
                            {lang.subtitle}
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {validationError && (
              <div
                role="alert"
                className="mt-3 rounded-md border border-slate-300 bg-slate-50 px-3 py-2 text-xs text-slate-800"
              >
                {validationError}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="mt-4 w-full cursor-pointer rounded-md bg-slate-900 px-3.5 py-2 text-sm font-medium text-white transition-colors duration-150 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading
                ? isCloning
                  ? "Cloning & indexing repository..."
                  : "Uploading & indexing repository..."
                : "Upload Repository"}
            </button>

            {previousRepoId && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3">
                <div className="min-w-0 truncate text-xs text-slate-500">
                  Recent:{" "}
                  <span className="font-medium text-slate-700">
                    {previousRepoName || previousRepoId.slice(0, 8)}
                  </span>
                  {previousLang ? ` (${previousLang.toUpperCase()})` : ""}
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => navigate("/report")}
                    className="cursor-pointer rounded border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                  >
                    Open Report
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/graph")}
                    className="cursor-pointer rounded border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                  >
                    Open Graph
                  </button>
                </div>
              </div>
            )}
          </form>
        )}
      </div>
    </div>
  );
}

export default UploadRepository;
