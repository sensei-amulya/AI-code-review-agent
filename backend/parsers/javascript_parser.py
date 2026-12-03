"""Tree-sitter based structural parser for JavaScript and JSX."""

from tree_sitter import Language, Parser
import tree_sitter_javascript as ts_js

from parsers.base_parser import BaseParser

_JS_LANGUAGE = Language(ts_js.language())


class TreeSitterJSLikeParser(BaseParser):
    """Shared Tree-sitter AST walker for JavaScript, JSX, TypeScript, and TSX."""

    language = "javascript"

    def _get_parser(self, file_info: dict) -> Parser:
        return Parser(_JS_LANGUAGE)

    def parse_file(self, file_info: dict, content: str) -> dict:
        result = self.empty_result(file_info, self.language, content)
        source_bytes = content.encode("utf-8", errors="replace")
        parser = self._get_parser(file_info)
        tree = parser.parse(source_bytes)
        root = tree.root_node

        if root.has_error:
            result["syntax_errors"].append(
                {"message": "Tree-sitter detected syntax error(s) in file.", "line": 1}
            )

        imports: set[str] = set()
        exports: set[str] = set()
        calls: set[str] = set()
        method_calls: list[tuple[str, str]] = []

        self._walk(root, source_bytes, result, imports, exports, calls, method_calls)

        result["imports"] = sorted(imports)
        result["exports"] = sorted(exports)
        result["calls"] = sorted(calls)
        result["method_calls"] = method_calls
        return result

    def _node_text(self, node, source_bytes: bytes) -> str:
        return source_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    def _walk(
        self,
        node,
        source_bytes: bytes,
        result: dict,
        imports: set[str],
        exports: set[str],
        calls: set[str],
        method_calls: list[tuple[str, str]],
        current_class: str | None = None,
    ) -> None:
        ntype = node.type

        if ntype == "import_statement":
            source_node = node.child_by_field_name("source")
            if source_node is not None:
                imports.add(self._node_text(source_node, source_bytes).strip("'\""))

        elif ntype == "export_statement":
            decl = node.child_by_field_name("declaration")
            if decl is not None:
                name_node = decl.child_by_field_name("name")
                if name_node is not None:
                    exports.add(self._node_text(name_node, source_bytes))

        elif ntype == "class_declaration":
            name_node = node.child_by_field_name("name")
            class_name = self._node_text(name_node, source_bytes) if name_node else "AnonymousClass"
            result["classes"].append(class_name)

            inherits, implements = self._extract_class_heritage(node, source_bytes)
            if inherits or implements:
                result["relationships"].append(
                    {"class": class_name, "inherits": inherits, "implements": implements}
                )

            result["symbols"].append(
                {
                    "type": "class",
                    "name": class_name,
                    "class_name": class_name,
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "args": [],
                    "bases": inherits,
                }
            )
            for child in node.children:
                self._walk(
                    child,
                    source_bytes,
                    result,
                    imports,
                    exports,
                    calls,
                    method_calls,
                    current_class=class_name,
                )
            return

        elif ntype == "interface_declaration":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                iface_name = self._node_text(name_node, source_bytes)
                result["interfaces"].append(iface_name)
                result["symbols"].append(
                    {
                        "type": "interface",
                        "name": iface_name,
                        "class_name": None,
                        "start_line": node.start_point[0] + 1,
                        "end_line": node.end_point[0] + 1,
                        "args": [],
                    }
                )

        elif ntype == "type_alias_declaration":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                type_name = self._node_text(name_node, source_bytes)
                result["type_aliases"].append(type_name)
                result["symbols"].append(
                    {
                        "type": "type_alias",
                        "name": type_name,
                        "class_name": None,
                        "start_line": node.start_point[0] + 1,
                        "end_line": node.end_point[0] + 1,
                        "args": [],
                    }
                )

        elif ntype == "function_declaration":
            name_node = node.child_by_field_name("name")
            func_name = self._node_text(name_node, source_bytes) if name_node else "anonymous"
            result["functions"].append(func_name)
            result["symbols"].append(
                {
                    "type": "function",
                    "name": func_name,
                    "class_name": None,
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "args": self._extract_params(node, source_bytes),
                }
            )

        elif ntype == "method_definition":
            name_node = node.child_by_field_name("name")
            method_name = self._node_text(name_node, source_bytes) if name_node else "method"
            full_name = f"{current_class}.{method_name}" if current_class else method_name
            result["methods"].append(full_name)
            result["symbols"].append(
                {
                    "type": "method",
                    "name": method_name,
                    "class_name": current_class,
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "args": self._extract_params(node, source_bytes),
                }
            )

        elif ntype == "variable_declarator":
            name_node = node.child_by_field_name("name")
            val_node = node.child_by_field_name("value")
            if name_node is not None and val_node is not None and val_node.type in {
                "arrow_function",
                "function_expression",
                "function",
            }:
                var_name = self._node_text(name_node, source_bytes)
                result["functions"].append(var_name)
                result["symbols"].append(
                    {
                        "type": "function",
                        "name": var_name,
                        "class_name": None,
                        "start_line": node.start_point[0] + 1,
                        "end_line": val_node.end_point[0] + 1,
                        "args": self._extract_params(val_node, source_bytes),
                    }
                )

        elif ntype == "call_expression":
            func_node = node.child_by_field_name("function")
            if func_node is not None:
                func_text = self._node_text(func_node, source_bytes)
                calls.add(func_text)
                if func_text == "require":
                    args_node = node.child_by_field_name("arguments")
                    if args_node and args_node.named_children:
                        first_arg = args_node.named_children[0]
                        if first_arg.type == "string":
                            imports.add(self._node_text(first_arg, source_bytes).strip("'\""))
                elif "." in func_text:
                    parts = func_text.split(".", 1)
                    method_calls.append((parts[0], parts[1]))

        for child in node.children:
            self._walk(
                child, source_bytes, result, imports, exports, calls, method_calls, current_class
            )

    def _extract_params(self, node, source_bytes: bytes) -> list[str]:
        params_node = node.child_by_field_name("parameters")
        if params_node is None:
            return []
        params: list[str] = []
        for child in params_node.named_children:
            text = self._node_text(child, source_bytes).strip()
            if text:
                params.append(text)
        return params

    def _extract_class_heritage(self, class_node, source_bytes: bytes) -> tuple[list[str], list[str]]:
        inherits: list[str] = []
        implements: list[str] = []
        for child in class_node.children:
            if child.type == "class_heritage":
                text = self._node_text(child, source_bytes)
                if "extends" in text:
                    after = text.split("extends", 1)[1].split("implements", 1)[0].strip()
                    if after:
                        inherits.extend([p.strip() for p in after.split(",") if p.strip()])
                if "implements" in text:
                    after = text.split("implements", 1)[1].strip()
                    if after:
                        implements.extend([p.strip() for p in after.split(",") if p.strip()])
        return inherits, implements


class JavaScriptParser(TreeSitterJSLikeParser):
    """Parses JavaScript and JSX files using tree-sitter-javascript."""

    language = "javascript"
