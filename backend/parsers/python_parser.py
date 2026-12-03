"""Python AST-based structural parser."""

import ast
from parsers.base_parser import BaseParser


class PythonParser(BaseParser):
    """Parses Python source files using the built-in ast module."""

    language = "python"

    def parse_file(self, file_info: dict, content: str) -> dict:
        result = self.empty_result(file_info, self.language, content)
        lines = content.splitlines()

        try:
            tree = ast.parse(content, filename=file_info["path"])
        except SyntaxError as exc:
            result["syntax_errors"].append(
                {
                    "message": str(exc.msg),
                    "line": exc.lineno or 1,
                    "offset": exc.offset or 0,
                }
            )
            return result

        # Collect imports
        imports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
        result["imports"] = sorted(set(imports))

        # Collect top-level classes and functions, plus methods inside classes
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                self._extract_class(node, result, lines)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._extract_function(node, result, class_name=None, lines=lines)

        # Collect function/method calls
        calls: list[str] = []
        method_calls: list[tuple[str, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    calls.append(node.func.id)
                elif isinstance(node.func, ast.Attribute) and isinstance(
                    node.func.value, ast.Name
                ):
                    calls.append(f"{node.func.value.id}.{node.func.attr}")
                    method_calls.append((node.func.value.id, node.func.attr))
        result["calls"] = sorted(set(calls))
        result["method_calls"] = method_calls

        return result

    def _extract_class(self, node: ast.ClassDef, result: dict, lines: list[str]) -> None:
        result["classes"].append(node.name)
        bases = [self._unparse_name(b) for b in node.bases if self._unparse_name(b)]
        if bases:
            result["relationships"].append(
                {"class": node.name, "inherits": bases, "implements": []}
            )

        start_line = node.lineno
        end_line = getattr(node, "end_lineno", None) or start_line
        result["symbols"].append(
            {
                "type": "class",
                "name": node.name,
                "class_name": node.name,
                "start_line": start_line,
                "end_line": end_line,
                "docstring": ast.get_docstring(node) or "",
                "args": [],
                "bases": bases,
            }
        )

        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._extract_function(item, result, class_name=node.name, lines=lines)

    def _extract_function(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        result: dict,
        class_name: str | None,
        lines: list[str],
    ) -> None:
        args = [a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
        start_line = node.lineno
        end_line = getattr(node, "end_lineno", None) or start_line

        if class_name:
            result["methods"].append(f"{class_name}.{node.name}")
            sym_type = "method"
        else:
            result["functions"].append(node.name)
            sym_type = "function"

        result["symbols"].append(
            {
                "type": sym_type,
                "name": node.name,
                "class_name": class_name,
                "start_line": start_line,
                "end_line": end_line,
                "docstring": ast.get_docstring(node) or "",
                "args": args,
                "is_async": isinstance(node, ast.AsyncFunctionDef),
            }
        )

    @staticmethod
    def _unparse_name(node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            prefix = PythonParser._unparse_name(node.value)
            return f"{prefix}.{node.attr}" if prefix else node.attr
        return ""
