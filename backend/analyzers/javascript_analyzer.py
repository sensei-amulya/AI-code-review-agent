"""JavaScript repository analyzer."""

from analyzers.base_analyzer import BaseAnalyzer
from parsers.javascript_parser import JavaScriptParser


class JavaScriptAnalyzer(BaseAnalyzer):
    """Analyzer for JavaScript repositories (Node.js, Express.js, React, Standard JS)."""

    language = "javascript"

    def __init__(self) -> None:
        self.parser = JavaScriptParser()
