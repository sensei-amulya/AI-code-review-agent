"""Multi-language dependency and framework parser."""

from detectors.framework_detector import detect_frameworks_and_dependencies


def parse_dependencies(
    repo_path: str,
    metadata_files: list[dict],
    language: str = "python",
    parsed_files: list[dict] | None = None,
) -> dict:
    """Parse dependencies and frameworks for the selected programming language."""
    return detect_frameworks_and_dependencies(
        repo_path=repo_path,
        language=language,
        metadata_files=metadata_files,
        parsed_files=parsed_files,
    )
