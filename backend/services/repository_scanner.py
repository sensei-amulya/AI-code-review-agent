"""Language-aware repository scanner."""

import os

from detectors.language_validator import (
    COMMON_IGNORE_DIRS,
    CROSS_LANGUAGE_METADATA_FILES,
    IGNORED_FILE_SUFFIXES,
    get_language_config,
)


def scan_repository(repo_path: str, language: str = "python") -> dict:
    """Scan a repository for source files matching the selected language and relevant metadata."""
    config = get_language_config(language)
    code_extensions = config["code_extensions"]
    lang_metadata_files = config["metadata_files"]
    lang_metadata_exts = config["metadata_extensions"]

    code_files: list[dict] = []
    metadata_files: list[dict] = []

    for root, dirs, filenames in os.walk(repo_path):
        dirs[:] = [
            d for d in dirs if d not in COMMON_IGNORE_DIRS and not d.startswith(".")
        ]

        for filename in filenames:
            lower_name = filename.lower()
            if lower_name.endswith(IGNORED_FILE_SUFFIXES):
                continue

            ext = os.path.splitext(filename)[1].lower()
            is_code = ext in code_extensions
            is_metadata = (
                lower_name in lang_metadata_files
                or lower_name in CROSS_LANGUAGE_METADATA_FILES
                or (not is_code and ext in lang_metadata_exts)
            )

            if not is_code and not is_metadata:
                continue

            full_path = os.path.join(root, filename)
            relative_path = os.path.relpath(full_path, repo_path).replace("\\", "/")

            try:
                size = os.path.getsize(full_path)
            except OSError:
                size = 0

            file_info = {
                "name": filename,
                "path": relative_path,
                "extension": ext,
                "size": size,
                "language": language if is_code else None,
            }

            if is_code:
                code_files.append(file_info)
            else:
                metadata_files.append(file_info)

    return {
        "repository": os.path.basename(repo_path),
        "language": language,
        "total_code_files": len(code_files),
        "total_metadata_files": len(metadata_files),
        "total_files": len(code_files) + len(metadata_files),
        "code_files": code_files,
        "metadata_files": metadata_files,
    }
