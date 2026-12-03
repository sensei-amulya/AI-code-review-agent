"""Factory for selecting language-specific analyzers and parsers."""

from analyzers.base_analyzer import BaseAnalyzer
from analyzers.csharp_analyzer import CSharpAnalyzer
from analyzers.javascript_analyzer import JavaScriptAnalyzer
from analyzers.python_analyzer import PythonAnalyzer
from analyzers.typescript_analyzer import TypeScriptAnalyzer
from detectors.language_validator import validate_language
from parsers.base_parser import BaseParser

_ANALYZER_MAP = {
    "python": PythonAnalyzer,
    "javascript": JavaScriptAnalyzer,
    "typescript": TypeScriptAnalyzer,
    "csharp": CSharpAnalyzer,
}


def get_analyzer(language: str) -> BaseAnalyzer:
    """Return an analyzer instance for the validated programming language."""
    lang = validate_language(language)
    return _ANALYZER_MAP[lang]()


def get_parser(language: str) -> BaseParser:
    """Return a parser instance for the validated programming language."""
    return get_analyzer(language).parser
