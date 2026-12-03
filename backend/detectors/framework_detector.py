"""Framework and dependency detection for Python, JavaScript, and TypeScript."""

import json
import os
import re
import xml.etree.ElementTree as ET

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None


def detect_frameworks_and_dependencies(
    repo_path: str,
    language: str,
    metadata_files: list[dict],
    parsed_files: list[dict] | None = None,
) -> dict:
    """Detect frameworks, packages, and dependency metadata for a repository."""
    packages: list[dict] = []
    frameworks: list[str] = []
    package_managers: list[str] = []

    meta_paths = {m["path"] for m in metadata_files}

    if language == "python":
        packages.extend(_parse_python_dependencies(repo_path, meta_paths, package_managers))
        frameworks = _detect_python_frameworks(packages, parsed_files or [])
    elif language in {"javascript", "typescript"}:
        packages.extend(_parse_node_dependencies(repo_path, meta_paths, package_managers))
        frameworks = _detect_js_ts_frameworks(
            language, packages, meta_paths, parsed_files or []
        )
    elif language == "csharp":
        packages.extend(_parse_dotnet_dependencies(repo_path, meta_paths, package_managers))
        frameworks = _detect_dotnet_frameworks(repo_path, meta_paths, packages, parsed_files or [])

    source_dependencies = []
    for pf in parsed_files or []:
        source_dependencies.append(
            {
                "path": pf["path"],
                "imports": pf.get("imports", []),
            }
        )

    return {
        "language": language,
        "frameworks": frameworks,
        "packages": packages,
        "package_managers": sorted(set(package_managers)),
        "project_references": [],
        "source_dependencies": source_dependencies,
    }


def _parse_python_dependencies(
    repo_path: str, meta_paths: set[str], package_managers: list[str]
) -> list[dict]:
    packages: list[dict] = []
    seen: set[str] = set()

    for rel_path in sorted(meta_paths):
        lower_name = os.path.basename(rel_path).lower()
        full_path = os.path.join(repo_path, rel_path)
        if not os.path.isfile(full_path):
            continue

        if lower_name == "requirements.txt" or (
            lower_name.startswith("requirements") and lower_name.endswith(".txt")
        ):
            package_managers.append("pip")
            try:
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or line.startswith("-"):
                            continue
                        match = re.match(r"^([A-Za-z0-9_.\-]+)\s*([=<>!~]+.+)?", line)
                        if match:
                            name = match.group(1)
                            version = (match.group(2) or "").strip() or None
                            if name.lower() not in seen:
                                seen.add(name.lower())
                                packages.append({"name": name, "version": version})
            except OSError:
                pass

        elif lower_name == "pyproject.toml" and tomllib is not None:
            package_managers.append("pyproject")
            try:
                with open(full_path, "rb") as f:
                    data = tomllib.load(f)
                deps = data.get("project", {}).get("dependencies", [])
                poetry_deps = (
                    data.get("tool", {}).get("poetry", {}).get("dependencies", {})
                )
                for dep in deps:
                    match = re.match(r"^([A-Za-z0-9_.\-]+)\s*(.*)", str(dep))
                    if match:
                        name = match.group(1)
                        if name.lower() not in seen:
                            seen.add(name.lower())
                            packages.append(
                                {"name": name, "version": match.group(2).strip() or None}
                            )
                if isinstance(poetry_deps, dict):
                    for name, ver in poetry_deps.items():
                        if name.lower() != "python" and name.lower() not in seen:
                            seen.add(name.lower())
                            packages.append(
                                {
                                    "name": name,
                                    "version": str(ver) if isinstance(ver, str) else None,
                                }
                            )
            except Exception:
                pass

    return packages


def _parse_node_dependencies(
    repo_path: str, meta_paths: set[str], package_managers: list[str]
) -> list[dict]:
    packages: list[dict] = []
    seen: set[str] = set()

    for rel_path in sorted(meta_paths):
        if os.path.basename(rel_path).lower() != "package.json":
            continue
        package_managers.append("npm")
        full_path = os.path.join(repo_path, rel_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for section in ("dependencies", "devDependencies", "peerDependencies"):
                deps = data.get(section, {})
                if isinstance(deps, dict):
                    for name, version in deps.items():
                        if name not in seen:
                            seen.add(name)
                            packages.append(
                                {
                                    "name": name,
                                    "version": str(version) if version else None,
                                    "section": section,
                                }
                            )
        except Exception:
            pass

    return packages


def _detect_python_frameworks(packages: list[dict], parsed_files: list[dict]) -> list[str]:
    pkg_names = {p["name"].lower() for p in packages}
    imports = {imp.lower().split(".")[0] for pf in parsed_files for imp in pf.get("imports", [])}
    combined = pkg_names | imports

    detected: list[str] = []
    if "fastapi" in combined:
        detected.append("FastAPI")
    if "django" in combined:
        detected.append("Django")
    if "flask" in combined:
        detected.append("Flask")

    if not detected:
        detected.append("Standard Python")
    return detected


def _detect_js_ts_frameworks(
    language: str,
    packages: list[dict],
    meta_paths: set[str],
    parsed_files: list[dict],
) -> list[str]:
    pkg_names = {p["name"].lower() for p in packages}
    imports = {imp.lower().split("/")[0] for pf in parsed_files for imp in pf.get("imports", [])}
    combined = pkg_names | imports
    file_names = {os.path.basename(p).lower() for p in meta_paths}

    detected: list[str] = []
    if language == "typescript" and (
        "next" in combined or any(n.startswith("next.config.") for n in file_names)
    ):
        detected.append("Next.js")
    if "react" in combined or "react-dom" in combined:
        detected.append("React")
    if "express" in combined:
        detected.append("Express.js")
    if "node" in combined or any(
        imp.startswith("node:") or imp in {"fs", "path", "http", "https", "express"}
        for pf in parsed_files
        for imp in pf.get("imports", [])
    ) or "package.json" in file_names:
        if "Node.js" not in detected and "Next.js" not in detected and "React" not in detected:
            detected.append("Node.js")
        elif "express" in combined:
            detected.append("Node.js")

    if not detected:
        detected.append("Standard TypeScript" if language == "typescript" else "Standard JavaScript")
    return detected


def _parse_dotnet_dependencies(
    repo_path: str, meta_paths: set[str], package_managers: list[str]
) -> list[dict]:
    packages: list[dict] = []
    seen: set[str] = set()

    for rel_path in sorted(meta_paths):
        if not rel_path.lower().endswith(".csproj"):
            continue
        package_managers.append("nuget")
        full_path = os.path.join(repo_path, rel_path)
        try:
            tree = ET.parse(full_path)
            root = tree.getroot()
        except Exception:
            continue

        for pkg in root.findall(".//PackageReference"):
            name = pkg.attrib.get("Include")
            version = pkg.attrib.get("Version")
            if name and name not in seen:
                seen.add(name)
                packages.append({"name": name, "version": version})

    return packages


def _detect_dotnet_frameworks(
    repo_path: str,
    meta_paths: set[str],
    packages: list[dict],
    parsed_files: list[dict],
) -> list[str]:
    detected: list[str] = []
    pkg_names = {p["name"].lower() for p in packages}
    imports = {imp.lower() for pf in parsed_files for imp in pf.get("imports", [])}

    for rel_path in meta_paths:
        if rel_path.lower().endswith(".csproj"):
            try:
                tree = ET.parse(os.path.join(repo_path, rel_path))
                sdk = tree.getroot().attrib.get("Sdk", "")
                if "Microsoft.NET.Sdk.Web" in sdk and "ASP.NET Core" not in detected:
                    detected.append("ASP.NET Core")
                elif "Microsoft.NET.Sdk.BlazorWebAssembly" in sdk and "Blazor" not in detected:
                    detected.append("Blazor")
            except Exception:
                pass

    if any("entityframeworkcore" in p for p in pkg_names) or any(
        "microsoft.entityframeworkcore" in imp for imp in imports
    ):
        detected.append("Entity Framework Core")
    if any(p.endswith(".razor") for p in meta_paths) or any(
        pf.get("path", "").endswith(".razor") for pf in parsed_files
    ):
        if "Blazor" not in detected:
            detected.append("Blazor")
    if any("microsoft.aspnetcore" in imp for imp in imports) and "ASP.NET Core" not in detected:
        detected.append("ASP.NET Core")

    if not detected:
        detected.append(".NET / C#")
    return detected
