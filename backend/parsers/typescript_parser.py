"""Tree-sitter based structural parser for TypeScript and TSX."""

from tree_sitter import Language, Parser
import tree_sitter_typescript as ts_ts

from parsers.javascript_parser import TreeSitterJSLikeParser

_TS_LANGUAGE = Language(ts_ts.language_typescript())
_TSX_LANGUAGE = Language(ts_ts.language_tsx())


class TypeScriptParser(TreeSitterJSLikeParser):
    """Parses TypeScript (.ts/.mts/.cts) and TSX (.tsx) files using tree-sitter-typescript."""

    language = "typescript"

    def _get_parser(self, file_info: dict) -> Parser:
        ext = file_info.get("extension", "").lower()
        if not ext and "." in file_info.get("name", ""):
            ext = "." + file_info["name"].rsplit(".", 1)[-1].lower()
        if ext == ".tsx":
            return Parser(_TSX_LANGUAGE)
        return Parser(_TS_LANGUAGE)
