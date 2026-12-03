"""Base analyzer interface for language-specific repository analysis."""

from abc import ABC
from services.file_service import read_file


class BaseAnalyzer(ABC):
    """Common interface for all language analyzers."""

    language: str = ""
    parser = None

    def parse_file(self, file_info: dict, content: str) -> dict:
        """Parse a single source file using the language parser."""
        return self.parser.parse_file(file_info, content)

    def parse_repository(self, repo_path: str, code_files: list[dict]) -> list[dict]:
        """Parse all selected-language source files in a repository."""
        parsed_files: list[dict] = []
        for file_info in code_files:
            content = read_file(repo_path, file_info["path"])
            if content is None or not content.strip():
                continue
            parsed_files.append(self.parse_file(file_info, content))
        return parsed_files
