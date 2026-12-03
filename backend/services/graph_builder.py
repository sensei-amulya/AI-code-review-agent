"""Local Knowledge Graph builder and JSON persistence (Neo4j-independent fallback)."""

import json
import os
from config import INDEX_FOLDER


def build_local_graph(
    repo_id: str,
    parsed_files: list[dict],
    dependencies: dict,
    language: str,
    issues: list[dict] | None = None,
) -> dict:
    """Build a React Force Graph compatible nodes/links dictionary from parsed code."""
    nodes: dict[str, dict] = {}
    links: list[dict] = []
    seen_links: set[tuple[str, str, str]] = set()

    def add_node(node_id: str, label: str, node_type: str, props: dict | None = None):
        if node_id not in nodes:
            nodes[node_id] = {
                "id": node_id,
                "label": label,
                "type": node_type,
                "language": language,
                "properties": props or {"name": label},
            }

    def add_link(source: str, target: str, label: str):
        key = (source, target, label)
        if key not in seen_links and source in nodes and target in nodes:
            seen_links.add(key)
            links.append({"source": source, "target": target, "label": label})

    repo_node_id = f"{repo_id}::repo"
    add_node(repo_node_id, f"Repo ({language})", "Repository", {"id": repo_id, "language": language})

    for pf in parsed_files:
        fpath = pf["path"]
        file_node_id = f"{repo_id}::file::{fpath}"
        add_node(
            file_node_id,
            pf.get("name") or fpath,
            "File",
            {"name": pf.get("name"), "path": fpath, "language": pf.get("language") or language},
        )
        add_link(repo_node_id, file_node_id, "CONTAINS")

        for cls in pf.get("classes", []):
            cls_id = f"{repo_id}::class::{cls}"
            add_node(cls_id, cls, "Class", {"name": cls, "language": language})
            add_link(file_node_id, cls_id, "DEFINES")

        for iface in pf.get("interfaces", []):
            iface_id = f"{repo_id}::interface::{iface}"
            add_node(iface_id, iface, "Interface", {"name": iface, "language": language})
            add_link(file_node_id, iface_id, "DEFINES")

        for fn in pf.get("functions", [])[:30]:
            fn_id = f"{repo_id}::fn::{fpath}::{fn}"
            add_node(fn_id, fn, "Function", {"name": fn, "file": fpath, "language": language})
            add_link(file_node_id, fn_id, "DEFINES")

        for method in pf.get("methods", [])[:30]:
            m_id = f"{repo_id}::method::{fpath}::{method}"
            add_node(m_id, method, "Method", {"name": method, "file": fpath, "language": language})
            add_link(file_node_id, m_id, "CONTAINS")

        for rel in pf.get("relationships", []):
            c_id = f"{repo_id}::class::{rel.get('class')}"
            for parent in rel.get("inherits", []):
                p_id = f"{repo_id}::class::{parent}"
                add_node(p_id, parent, "Class", {"name": parent, "language": language})
                add_link(c_id, p_id, "EXTENDS")
            for iface in rel.get("implements", []):
                i_id = f"{repo_id}::interface::{iface}"
                add_node(i_id, iface, "Interface", {"name": iface, "language": language})
                add_link(c_id, i_id, "IMPLEMENTS")

    for source in dependencies.get("source_dependencies", []):
        file_node_id = f"{repo_id}::file::{source.get('path', '')}"
        for imp in source.get("imports", [])[:20]:
            lib_id = f"{repo_id}::lib::{imp}"
            add_node(lib_id, imp, "Library", {"name": imp})
            add_link(file_node_id, lib_id, "IMPORTS")

    # Cross-file CALLS edges: match calls in file A to functions/classes defined in other files
    symbol_index: dict[str, tuple[str, str]] = {}
    for pf in parsed_files:
        fpath = pf["path"]
        for fn in pf.get("functions", []):
            symbol_index[fn] = (f"{repo_id}::fn::{fpath}::{fn}", fpath)
        for cls in pf.get("classes", []):
            symbol_index[cls] = (f"{repo_id}::class::{cls}", fpath)

    for pf in parsed_files:
        caller_file = pf["path"]
        caller_file_id = f"{repo_id}::file::{caller_file}"
        for call_name in pf.get("calls", []):
            short_name = call_name.split(".")[-1]
            target_info = symbol_index.get(short_name)
            if target_info and target_info[1] != caller_file:
                add_link(caller_file_id, target_info[0], "CALLS")

    for idx, issue in enumerate(issues or []):
        fpath = issue.get("file_path") or issue.get("file") or ""
        file_node_id = f"{repo_id}::file::{fpath}"
        issue_id = f"{repo_id}::issue::{idx}"
        add_node(
            issue_id,
            issue.get("title") or issue.get("rule") or "Issue",
            "Issue",
            {
                "rule": issue.get("rule"),
                "severity": issue.get("severity"),
                "file": fpath,
                "line": issue.get("line_number"),
            },
        )
        if file_node_id in nodes:
            add_link(file_node_id, issue_id, "HAS_ISSUE")
        else:
            add_link(repo_node_id, issue_id, "HAS_ISSUE")

    return {"nodes": list(nodes.values()), "links": links}


def save_local_graph(repo_id: str, graph: dict) -> str:
    os.makedirs(INDEX_FOLDER, exist_ok=True)
    path = os.path.join(INDEX_FOLDER, f"{repo_id}.graph.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2)
    return path


def load_local_graph(repo_id: str) -> dict | None:
    path = os.path.join(INDEX_FOLDER, f"{repo_id}.graph.json")
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_local_node_details(node_id: str) -> dict | None:
    """Look up node properties and connected children from saved .graph.json files."""
    if not os.path.isdir(INDEX_FOLDER):
        return None
    repo_prefix = node_id.split("::", 1)[0] if "::" in node_id else None
    candidates = (
        [f"{repo_prefix}.graph.json"]
        if repo_prefix and os.path.exists(os.path.join(INDEX_FOLDER, f"{repo_prefix}.graph.json"))
        else [f for f in os.listdir(INDEX_FOLDER) if f.endswith(".graph.json")]
    )

    for fname in candidates:
        path = os.path.join(INDEX_FOLDER, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                graph = json.load(f)
        except Exception:
            continue

        node_map = {n["id"]: n for n in graph.get("nodes", [])}
        if node_id not in node_map:
            continue

        target_node = node_map[node_id]
        children = []
        for link in graph.get("links", []):
            src = link.get("source") if isinstance(link.get("source"), str) else link.get("source", {}).get("id")
            tgt = link.get("target") if isinstance(link.get("target"), str) else link.get("target", {}).get("id")
            if src == node_id and tgt in node_map:
                tgt_node = node_map[tgt]
                children.append(
                    {
                        "relationship": link.get("label", "RELATED"),
                        "target": [tgt_node.get("type", "Node")],
                        "properties": tgt_node.get("properties", {"name": tgt_node.get("label")}),
                    }
                )
        return {
            "type": target_node.get("type", "Node"),
            "properties": target_node.get("properties", {"name": target_node.get("label")}),
            "children": children,
        }
    return None


def get_cross_file_context(repo_id: str, file_paths: list[str]) -> dict:
    """Return 1-hop graph relationships and related file paths for Graph-Augmented RAG."""
    graph = load_local_graph(repo_id)
    if not graph:
        return {"relationships": [], "related_files": []}

    node_map = {n["id"]: n for n in graph.get("nodes", [])}
    target_file_ids = {f"{repo_id}::file::{fp}" for fp in file_paths if fp}

    relationships: list[str] = []
    related_files: set[str] = set()
    defined_symbol_ids: set[str] = set()

    for link in graph.get("links", []):
        src = link.get("source") if isinstance(link.get("source"), str) else link.get("source", {}).get("id")
        tgt = link.get("target") if isinstance(link.get("target"), str) else link.get("target", {}).get("id")
        rel = link.get("label", "")

        if src in target_file_ids and tgt in node_map:
            src_label = node_map[src].get("properties", {}).get("path") or node_map[src].get("label")
            tgt_node = node_map[tgt]
            tgt_label = tgt_node.get("label")
            relationships.append(f"{src_label} -[{rel}]-> {tgt_node.get('type')}:{tgt_label}")
            if rel in {"DEFINES", "CONTAINS"}:
                defined_symbol_ids.add(tgt)
            tgt_file = tgt_node.get("properties", {}).get("file")
            if tgt_file and tgt_file not in file_paths:
                related_files.add(tgt_file)

    # Second pass: find EXTENDS / IMPLEMENTS / CALLS on symbols defined in target files
    for link in graph.get("links", []):
        src = link.get("source") if isinstance(link.get("source"), str) else link.get("source", {}).get("id")
        tgt = link.get("target") if isinstance(link.get("target"), str) else link.get("target", {}).get("id")
        rel = link.get("label", "")
        if rel in {"EXTENDS", "IMPLEMENTS", "CALLS"} and (src in defined_symbol_ids or tgt in defined_symbol_ids):
            if src in node_map and tgt in node_map:
                relationships.append(
                    f"{node_map[src].get('label')} -[{rel}]-> {node_map[tgt].get('label')}"
                )
                for node in (node_map[src], node_map[tgt]):
                    f_ref = node.get("properties", {}).get("file") or node.get("properties", {}).get("path")
                    if f_ref and f_ref not in file_paths:
                        related_files.add(f_ref)

    return {
        "relationships": list(dict.fromkeys(relationships))[:25],
        "related_files": sorted(related_files)[:5],
    }
