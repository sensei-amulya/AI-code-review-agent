"""C# / .NET repository analyzer."""

from analyzers.base_analyzer import BaseAnalyzer
from parsers.csharp_parser import CSharpParser


class CSharpAnalyzer(BaseAnalyzer):
    """Analyzer for C# / .NET repositories (ASP.NET Core, Blazor, EF Core, Standard .NET)."""

    language = "csharp"

    def __init__(self) -> None:
        self.parser = CSharpParser()
