"""Centralized language configuration and input validation."""

import re
from urllib.parse import urlparse

SUPPORTED_LANGUAGES = {
    "python": {
        "name": "Python",
        "code_extensions": {".py"},
        "metadata_files": {
            "requirements.txt",
            "pyproject.toml",
            "setup.py",
            "setup.cfg",
            "pipfile",
            "poetry.lock",
        },
        "metadata_extensions": {".toml", ".cfg", ".ini", ".txt", ".json", ".yml", ".yaml", ".md"},
        "frameworks": ["django", "flask", "fastapi"],
    },
    "javascript": {
        "name": "JavaScript",
        "code_extensions": {".js", ".jsx", ".mjs", ".cjs"},
        "metadata_files": {"package.json", ".eslintrc", ".eslintrc.json", ".eslintrc.js"},
        "metadata_extensions": {".json", ".yml", ".yaml", ".md"},
        "frameworks": ["react", "express", "node"],
    },
    "typescript": {
        "name": "TypeScript",
        "code_extensions": {".ts", ".tsx", ".mts", ".cts"},
        "metadata_files": {
            "package.json",
            "tsconfig.json",
            "next.config.js",
            "next.config.mjs",
            "next.config.ts",
        },
        "metadata_extensions": {".json", ".yml", ".yaml", ".md"},
        "frameworks": ["nextjs", "react", "express", "node"],
    },
    "csharp": {
        "name": "C# (.NET)",
        "code_extensions": {".cs", ".razor", ".cshtml"},
        "metadata_files": {"global.json", "packages.config", "Directory.Build.props"},
        "metadata_extensions": {".csproj", ".sln", ".props", ".targets", ".config", ".json", ".xml", ".yml", ".yaml", ".md"},
        "frameworks": ["aspnet", "blazor", "efcore", "dotnet"],
    },
}

COMMON_IGNORE_DIRS = {
    ".git",
    ".vs",
    ".vscode",
    ".idea",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "out",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "bin",
    "obj",
    "packages",
    "vendor",
}

IGNORED_FILE_SUFFIXES = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".map",
    ".d.ts",
)

CROSS_LANGUAGE_METADATA_FILES = {
    "package.json",
    "tsconfig.json",
    "requirements.txt",
    "pyproject.toml",
    "setup.py",
    "pipfile",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
}


def validate_language(language: str | None) -> str:
    """Validate and normalize a user-selected programming language.

    Raises:
        ValueError: If language is missing or unsupported.
    """
    if not language or not isinstance(language, str):
        raise ValueError(
            "Programming language is required. Supported languages: python, javascript, typescript, csharp."
        )

    normalized = language.strip().lower()
    aliases = {"c#": "csharp", ".net": "csharp", "dotnet": "csharp", "cs": "csharp"}
    normalized = aliases.get(normalized, normalized)
    if normalized not in SUPPORTED_LANGUAGES:
        supported = ", ".join(sorted(SUPPORTED_LANGUAGES.keys()))
        raise ValueError(
            f"Unsupported programming language '{language}'. Supported languages: {supported}."
        )
    return normalized


def get_language_config(language: str) -> dict:
    """Return configuration dictionary for a validated language."""
    lang = validate_language(language)
    return SUPPORTED_LANGUAGES[lang]


def is_valid_github_url(repo_url: str | None) -> bool:
    """Validate that a repository URL is a safe HTTP(S) GitHub URL."""
    if not repo_url or not isinstance(repo_url, str):
        return False
    url = repo_url.strip()
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        return False
    path_parts = [p for p in parsed.path.split("/") if p]
    if len(path_parts) < 2:
        return False
    owner, repo = path_parts[0], path_parts[1].removesuffix(".git")
    valid_name = re.compile(r"^[A-Za-z0-9._-]+$")
    return bool(valid_name.match(owner) and valid_name.match(repo))
