"""Neo4j knowledge graph service supporting Python, JavaScript, and TypeScript."""

import logging
from neo4j import GraphDatabase

from config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER
from services.graph_builder import find_local_node_details, load_local_graph

logger = logging.getLogger(__name__)

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD),
)


def close_driver():
    driver.close()


def execute_query(query: str, parameters: dict | None = None) -> bool:
    """Execute a parameterized Cypher query safely; return False if Neo4j is unavailable."""
    try:
        with driver.session() as session:
            session.run(query, parameters or {})
        return True
    except Exception as exc:
        logger.warning("Neo4j query skipped (unavailable or error): %s", exc)
        return False


def create_repository(repo_id: str, language: str | None = None):
    query = """
    MERGE (r:Repository {id:$repo_id})
    SET r.language = coalesce($language, r.language)
    """
    execute_query(query, {"repo_id": repo_id, "language": language})


def create_file(repo_id: str, parsed_file: dict):
    query = """
    MATCH (r:Repository {id:$repo_id})
    MERGE (f:File {repo_id:$repo_id, path:$path})
    SET
        f.name = $name,
        f.namespace = $namespace,
        f.language = $language
    MERGE (r)-[:CONTAINS]->(f)
    """
    execute_query(
        query,
        {
            "repo_id": repo_id,
            "path": parsed_file["path"],
            "name": parsed_file["name"],
            "namespace": parsed_file.get("namespace"),
            "language": parsed_file.get("language"),
        },
    )


def create_module(repo_id: str, file_path: str, module_name: str, language: str | None = None):
    query = """
    MATCH (f:File {repo_id:$repo_id, path:$file})
    MERGE (m:Module {repo_id:$repo_id, name:$module})
    SET m.language = $language
    MERGE (f)-[:DEFINES]->(m)
    """
    execute_query(
        query,
        {"repo_id": repo_id, "file": file_path, "module": module_name, "language": language},
    )


def create_class(file_path: str, class_name: str, repo_id: str = "", language: str | None = None):
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    MERGE (c:Class {repo_id:$repo_id, name:$class})
    SET c.language = $language
    MERGE (f)-[:DEFINES]->(c)
    """
    execute_query(
        query,
        {"file": file_path, "class": class_name, "repo_id": repo_id, "language": language},
    )


def create_interface(
    file_path: str, interface_name: str, repo_id: str = "", language: str | None = None
):
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    MERGE (i:Interface {repo_id:$repo_id, name:$interface})
    SET i.language = $language
    MERGE (f)-[:DEFINES]->(i)
    """
    execute_query(
        query,
        {
            "file": file_path,
            "interface": interface_name,
            "repo_id": repo_id,
            "language": language,
        },
    )


def create_function(
    file_path: str, func_name: str, repo_id: str = "", language: str | None = None
):
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    MERGE (fn:Function {repo_id:$repo_id, name:$func})
    SET fn.language = $language
    MERGE (f)-[:DEFINES]->(fn)
    """
    execute_query(
        query,
        {"file": file_path, "func": func_name, "repo_id": repo_id, "language": language},
    )


def create_method(
    file_path: str, method_name: str, repo_id: str = "", language: str | None = None
):
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    MERGE (m:Method {repo_id:$repo_id, name:$method})
    SET m.language = $language
    MERGE (f)-[:CONTAINS]->(m)
    """
    execute_query(
        query,
        {"file": file_path, "method": method_name, "repo_id": repo_id, "language": language},
    )


def create_inheritance(child: str, parent: str, repo_id: str = ""):
    query = """
    MERGE (c:Class {repo_id:$repo_id, name:$child})
    MERGE (p:Class {repo_id:$repo_id, name:$parent})
    MERGE (c)-[:EXTENDS]->(p)
    """
    execute_query(query, {"child": child, "parent": parent, "repo_id": repo_id})


def create_interface_implementation(class_name: str, interface_name: str, repo_id: str = ""):
    query = """
    MERGE (c:Class {repo_id:$repo_id, name:$class})
    MERGE (i:Interface {repo_id:$repo_id, name:$interface})
    MERGE (c)-[:IMPLEMENTS]->(i)
    """
    execute_query(query, {"class": class_name, "interface": interface_name, "repo_id": repo_id})


def create_class_dependency(class_name: str, dependency: str, repo_id: str = ""):
    query = """
    MERGE (c1:Class {repo_id:$repo_id, name:$class})
    MERGE (c2:Class {repo_id:$repo_id, name:$dependency})
    MERGE (c1)-[:DEPENDS_ON]->(c2)
    """
    execute_query(query, {"class": class_name, "dependency": dependency, "repo_id": repo_id})


def create_library(name: str, repo_id: str = ""):
    query = """
    MERGE (l:Library {name:$name})
    """
    execute_query(query, {"name": name})


def create_project(repo_id: str, project_name: str):
    query = """
    MATCH (r:Repository {id:$repo_id})
    MERGE (p:Project {repo_id:$repo_id, name:$project})
    MERGE (r)-[:CONTAINS]->(p)
    """
    execute_query(query, {"repo_id": repo_id, "project": project_name})


def create_library_dependency(file_path: str, library_name: str, repo_id: str = ""):
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    MERGE (l:Library {name:$library})
    MERGE (f)-[:IMPORTS]->(l)
    """
    execute_query(query, {"file": file_path, "library": library_name, "repo_id": repo_id})


def create_project_dependency(project_name: str, reference: str, repo_id: str = ""):
    query = """
    MERGE (p1:Project {repo_id:$repo_id, name:$project})
    MERGE (p2:Project {repo_id:$repo_id, name:$reference})
    MERGE (p1)-[:DEPENDS_ON]->(p2)
    """
    execute_query(query, {"project": project_name, "reference": reference, "repo_id": repo_id})


def store_repository_graph(repo_id: str, parsed_files: list[dict], language: str | None = None):
    """Store complete multi-language repository graph in Neo4j."""
    create_repository(repo_id, language=language)

    for parsed_file in parsed_files:
        lang = parsed_file.get("language") or language
        path = parsed_file["path"]
        create_file(repo_id, parsed_file)

        if parsed_file.get("namespace"):
            create_module(repo_id, path, parsed_file["namespace"], language=lang)

        for cls in parsed_file.get("classes", []):
            create_class(path, cls, repo_id=repo_id, language=lang)

        for interface in parsed_file.get("interfaces", []):
            create_interface(path, interface, repo_id=repo_id, language=lang)

        for func in parsed_file.get("functions", []):
            create_function(path, func, repo_id=repo_id, language=lang)

        for method in parsed_file.get("methods", []):
            create_method(path, method, repo_id=repo_id, language=lang)


def create_issue(
    file_path: str,
    rule: str,
    severity: str,
    description: str,
    recommendation: str,
    owasp: str = "",
    repo_id: str = "",
):
    """Store issue found during code review."""
    query = """
    MATCH (f:File {path:$file})
    WHERE $repo_id = '' OR f.repo_id = $repo_id
    CREATE (i:Issue {
        rule:$rule,
        severity:$severity,
        description:$description,
        recommendation:$recommendation,
        owasp:$owasp
    })
    MERGE (f)-[:HAS_ISSUE]->(i)
    """
    execute_query(
        query,
        {
            "file": file_path,
            "rule": rule,
            "severity": severity,
            "description": description,
            "recommendation": recommendation,
            "owasp": owasp,
            "repo_id": repo_id,
        },
    )


def clear_repository(repo_id: str):
    """Delete an existing repository graph."""
    query = """
    MATCH (r:Repository {id:$repo_id})
    OPTIONAL MATCH (r)-[*]->(n)
    DETACH DELETE r, n
    """
    execute_query(query, {"repo_id": repo_id})


def get_graph_statistics():
    try:
        with driver.session() as session:
            result = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count")
            return [{"label": r["label"], "count": r["count"]} for r in result]
    except Exception as exc:
        logger.warning("Neo4j stats unavailable: %s", exc)
        return []


def get_repository_graph(repo_id: str) -> dict:
    """Return repository graph for React Force Graph."""
    try:
        with driver.session() as session:
            node_result = session.run(
                """
                MATCH (r:Repository {id:$repo_id})
                OPTIONAL MATCH (r)-[*0..]->(n)
                RETURN DISTINCT r, n
                """,
                {"repo_id": repo_id},
            )

            nodes = {}
            links = []

            for record in node_result:
                for node in [record["r"], record["n"]]:
                    if node is None:
                        continue
                    node_id = str(node.element_id)
                    if node_id not in nodes:
                        nodes[node_id] = {
                            "id": node_id,
                            "label": (
                                node.get("name")
                                or node.get("path")
                                or node.get("id")
                                or "Node"
                            ),
                            "type": list(node.labels)[0],
                            "language": node.get("language"),
                        }

            rel_result = session.run(
                """
                MATCH (r:Repository {id:$repo_id})
                OPTIONAL MATCH p=(r)-[*1..]->(n)
                UNWIND relationships(p) AS rel
                RETURN DISTINCT rel
                """,
                {"repo_id": repo_id},
            )

            for record in rel_result:
                rel = record["rel"]
                if rel is None:
                    continue
                links.append(
                    {
                        "source": str(rel.start_node.element_id),
                        "target": str(rel.end_node.element_id),
                        "label": rel.type,
                    }
                )

            if nodes:
                return {"nodes": list(nodes.values()), "links": links}
    except Exception as exc:
        logger.warning("Neo4j graph unavailable, using local graph fallback: %s", exc)

    local = load_local_graph(repo_id)
    return local if local is not None else {"nodes": [], "links": []}


def get_node_details(node_id: str):
    """Return complete information for a node (Neo4j or local graph fallback)."""
    query = """
    MATCH (n)
    WHERE elementId(n)=$node_id
    OPTIONAL MATCH (n)-[r]->(m)
    RETURN
        labels(n) AS labels,
        properties(n) AS props,
        collect({
            relationship:type(r),
            target:labels(m),
            properties:properties(m)
        }) AS children
    """
    try:
        with driver.session() as session:
            result = session.run(query, {"node_id": node_id}).single()
            if result is not None:
                return {
                    "type": result["labels"][0],
                    "properties": result["props"],
                    "children": result["children"],
                }
    except Exception as exc:
        logger.warning("Neo4j node details unavailable, using local fallback: %s", exc)

    return find_local_node_details(node_id)


def store_dependency_graph(repo_id: str, dependencies: dict):
    """Store dependency graph in Neo4j."""
    project_name = "MainProject"
    create_project(repo_id, project_name)

    for reference in dependencies.get("project_references", []):
        create_project_dependency(project_name, reference, repo_id=repo_id)

    for package in dependencies.get("packages", []):
        if package.get("name"):
            create_library(package["name"], repo_id=repo_id)

    for source in dependencies.get("source_dependencies", []):
        for library in source.get("imports", []):
            create_library_dependency(source["path"], library, repo_id=repo_id)


def store_class_relationships(parsed_files: list[dict], repo_id: str = ""):
    """Store inheritance, interfaces and dependencies."""
    for file in parsed_files:
        classes = file.get("classes", [])
        if not classes:
            continue
        current_class = classes[0]

        for relation in file.get("relationships", []):
            for parent in relation.get("inherits", []):
                create_inheritance(relation["class"], parent, repo_id=repo_id)
            for interface in relation.get("implements", []):
                create_interface_implementation(relation["class"], interface, repo_id=repo_id)

        for dependency in file.get("object_dependencies", []):
            create_class_dependency(current_class, dependency, repo_id=repo_id)
