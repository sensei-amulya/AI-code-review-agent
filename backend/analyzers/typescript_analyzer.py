"""TypeScript repository analyzer."""

from analyzers.base_analyzer import BaseAnalyzer
from parsers.typescript_parser import TypeScriptParser


class TypeScriptAnalyzer(BaseAnalyzer):
    """Analyzer for TypeScript repositories (Node.js, Express.js, React, Next.js, Standard TS)."""

    language = "typescript"

    def __init__(self) -> None:
        self.parser = TypeScriptParser()
