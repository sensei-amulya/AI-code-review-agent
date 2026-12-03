"""Base parser interface and shared helpers for language-specific AST/Tree-sitter parsers."""

from abc import ABC, abstractmethod


class BaseParser(ABC):
    """Abstract base class for language-specific source code parsers."""

    language: str = ""

    @abstractmethod
    def parse_file(self, file_info: dict, content: str) -> dict:
        """Parse a single source file into normalized structural metadata."""

    @staticmethod
    def empty_result(file_info: dict, language: str, content: str) -> dict:
        """Create a baseline normalized parse dictionary."""
        path = file_info["path"]
        module_name = path.rsplit(".", 1)[0].replace("/", ".")
        return {
            "name": file_info["name"],
            "path": path,
            "language": language,
            "namespace": module_name,
            "classes": [],
            "interfaces": [],
            "type_aliases": [],
            "functions": [],
            "methods": [],
            "imports": [],
            "exports": [],
            "calls": [],
            "relationships": [],
            "object_dependencies": [],
            "method_calls": [],
            "symbols": [],
            "syntax_errors": [],
            "content": content,
        }
