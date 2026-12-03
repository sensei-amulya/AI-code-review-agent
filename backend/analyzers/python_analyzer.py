"""Python repository analyzer."""

from analyzers.base_analyzer import BaseAnalyzer
from parsers.python_parser import PythonParser


class PythonAnalyzer(BaseAnalyzer):
    """Analyzer for Python repositories (Django, Flask, FastAPI, Standard Python)."""

    language = "python"

    def __init__(self) -> None:
        self.parser = PythonParser()
