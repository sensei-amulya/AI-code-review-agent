"""Language-aware repository parser service."""

from analyzers.factory import get_analyzer


def parse_repository(repo_path: str, code_files: list[dict], language: str = "python") -> list[dict]:
    """Parse all source files in a repository using the selected language analyzer."""
    analyzer = get_analyzer(language)
    return analyzer.parse_repository(repo_path, code_files)


def parse_file(file_info: dict, content: str, language: str = "python") -> dict:
    """Parse a single file using the selected language analyzer."""
    analyzer = get_analyzer(language)
    return analyzer.parse_file(file_info, content)
