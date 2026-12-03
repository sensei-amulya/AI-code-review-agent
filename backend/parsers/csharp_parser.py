"""Structural C# / .NET parser with brace-depth line range extraction."""

import re
from parsers.base_parser import BaseParser

USING_PATTERN = re.compile(r"^\s*using\s+([\w\.]+)\s*;", re.MULTILINE)
NAMESPACE_PATTERN = re.compile(r"namespace\s+([\w\.]+)")
CLASS_PATTERN = re.compile(
    r"(?:public|private|internal|protected)?\s*"
    r"(?:static|abstract|sealed|partial)?\s*"
    r"class\s+(\w+)(?:\s*:\s*([^{]+))?"
)
INTERFACE_PATTERN = re.compile(
    r"(?:public|internal|private|protected)?\s*"
    r"(?:partial\s+)?interface\s+(\w+)"
)
METHOD_PATTERN = re.compile(
    r"(?:public|private|protected|internal)\s+"
    r"(?:static\s+|virtual\s+|override\s+|async\s+)*"
    r"[\w<>\[\],\?\.]+\s+(\w+)\s*\(([^)]*)\)"
)
OBJECT_CREATION_PATTERN = re.compile(r"\bnew\s+(\w+)\s*\(")
METHOD_CALL_PATTERN = re.compile(r"(\w+)\.(\w+)\s*\(")


class CSharpParser(BaseParser):
    """Parses C# (.cs, .razor, .cshtml) files into normalized structural metadata."""

    language = "csharp"

    def parse_file(self, file_info: dict, content: str) -> dict:
        result = self.empty_result(file_info, self.language, content)
        lines = content.splitlines()

        ns_match = NAMESPACE_PATTERN.search(content)
        if ns_match:
            result["namespace"] = ns_match.group(1)

        result["imports"] = sorted(set(USING_PATTERN.findall(content)))
        result["object_dependencies"] = OBJECT_CREATION_PATTERN.findall(content)
        result["method_calls"] = METHOD_CALL_PATTERN.findall(content)
        result["calls"] = sorted({f"{a}.{b}" for a, b in result["method_calls"]})

        # Extract classes & inheritance
        for match in CLASS_PATTERN.finditer(content):
            cls_name = match.group(1)
            inheritance = match.group(2)
            result["classes"].append(cls_name)
            start_line = content[: match.start()].count("\n") + 1
            end_line = self._find_block_end(lines, start_line)

            inherits: list[str] = []
            implements: list[str] = []
            if inheritance:
                for parent in [p.strip() for p in inheritance.split(",") if p.strip()]:
                    if parent.startswith("I") and len(parent) > 1 and parent[1].isupper():
                        implements.append(parent)
                    else:
                        inherits.append(parent)
                result["relationships"].append(
                    {"class": cls_name, "inherits": inherits, "implements": implements}
                )

            result["symbols"].append(
                {
                    "type": "class",
                    "name": cls_name,
                    "class_name": cls_name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "args": [],
                    "bases": inherits,
                }
            )

        # Extract interfaces
        for match in INTERFACE_PATTERN.finditer(content):
            iface_name = match.group(1)
            result["interfaces"].append(iface_name)
            start_line = content[: match.start()].count("\n") + 1
            end_line = self._find_block_end(lines, start_line)
            result["symbols"].append(
                {
                    "type": "interface",
                    "name": iface_name,
                    "class_name": None,
                    "start_line": start_line,
                    "end_line": end_line,
                    "args": [],
                }
            )

        # Extract methods
        current_class = result["classes"][0] if result["classes"] else None
        for match in METHOD_PATTERN.finditer(content):
            method_name = match.group(1)
            if method_name in {"if", "for", "foreach", "while", "switch", "catch", "using"}:
                continue
            args = [a.strip() for a in match.group(2).split(",") if a.strip()]
            result["methods"].append(method_name)
            start_line = content[: match.start()].count("\n") + 1
            end_line = self._find_block_end(lines, start_line)
            result["symbols"].append(
                {
                    "type": "method",
                    "name": method_name,
                    "class_name": current_class,
                    "start_line": start_line,
                    "end_line": end_line,
                    "args": args,
                }
            )

        return result

    @staticmethod
    def _find_block_end(lines: list[str], start_line: int) -> int:
        depth = 0
        opened = False
        for idx in range(start_line - 1, len(lines)):
            line = lines[idx]
            depth += line.count("{") - line.count("}")
            if "{" in line:
                opened = True
            if opened and depth <= 0:
                return idx + 1
        return min(len(lines), start_line + 30)
