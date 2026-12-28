"""Comprehensive multi-language test suite for AI Code Review Agent."""

import os
import stat
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app import app
from detectors.framework_detector import detect_frameworks_and_dependencies
from detectors.language_validator import is_valid_github_url, validate_language
from parsers.csharp_parser import CSharpParser
from parsers.javascript_parser import JavaScriptParser
from parsers.python_parser import PythonParser
from parsers.typescript_parser import TypeScriptParser
from security.scanner_runner import run_static_analysis
from services.cache_service import find_cached_repository
from services.chunk_service import chunk_repository
from services.faiss_service import load_index
from services.file_service import read_file
from services.history_service import delete_history, get_history
from services.job_service import create_job, get_job, update_job
from services.repository_scanner import scan_repository
from services.retriever_service import retrieve_chunks, retrieve_with_graph_context
from services.review_service import analyze_repository, review_repository
from services.zip_service import extract_zip


class MultiLanguageTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    # --- Language & URL validation ---
    def test_language_validation(self):
        self.assertEqual(validate_language("Python"), "python")
        self.assertEqual(validate_language(" javascript "), "javascript")
        self.assertEqual(validate_language("TypeScript"), "typescript")
        self.assertEqual(validate_language("C#"), "csharp")
        self.assertEqual(validate_language(".NET"), "csharp")
        with self.assertRaises(ValueError):
            validate_language("")
        with self.assertRaises(ValueError):
            validate_language(None)
        with self.assertRaises(ValueError):
            validate_language("ruby")

    def test_github_url_validation(self):
        self.assertTrue(is_valid_github_url("https://github.com/octocat/Hello-World"))
        self.assertTrue(is_valid_github_url("https://github.com/octocat/Hello-World.git"))
        self.assertFalse(is_valid_github_url(""))
        self.assertFalse(is_valid_github_url("ftp://github.com/a/b"))
        self.assertFalse(is_valid_github_url("https://evil.com/a/b"))
        self.assertFalse(is_valid_github_url("https://github.com/onlyowner"))

    # --- Flask route validation ---
    def test_clone_missing_and_unsupported_language(self):
        res = self.client.post(
            "/clone",
            json={"repo_url": "https://github.com/octocat/Hello-World"},
        )
        self.assertEqual(res.status_code, 400)

        res2 = self.client.post(
            "/clone",
            json={"repo_url": "https://github.com/octocat/Hello-World", "language": "ruby"},
        )
        self.assertEqual(res2.status_code, 400)

        res3 = self.client.post(
            "/clone",
            json={"repo_url": "not-a-url", "language": "python"},
        )
        self.assertEqual(res3.status_code, 400)

    # --- Python parsing, framework detection, syntax errors, and scanners ---
    def test_python_fastapi_and_syntax_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "requirements.txt"), "w") as f:
                f.write("fastapi==0.115.0\nuvicorn==0.30.0\n")
            with open(os.path.join(tmp, "main.py"), "w") as f:
                f.write(
                    'from fastapi import FastAPI\n'
                    'import sqlite3\n\n'
                    'app = FastAPI()\n\n'
                    'def get_user(user_id: str):\n'
                    '    """Fetch user."""\n'
                    '    conn = sqlite3.connect("db.sqlite")\n'
                    '    return conn.execute("SELECT * FROM users WHERE id = " + user_id).fetchall()\n'
                )
            with open(os.path.join(tmp, "broken.py"), "w") as f:
                f.write("def bad_func(:\n    pass\n")

            scan = scan_repository(tmp, language="python")
            self.assertEqual(scan["total_code_files"], 2)

            parser = PythonParser()
            parsed = [
                parser.parse_file(fi, read_file(tmp, fi["path"]))
                for fi in scan["code_files"]
            ]
            broken = next(p for p in parsed if p["name"] == "broken.py")
            self.assertTrue(len(broken["syntax_errors"]) > 0)

            deps = detect_frameworks_and_dependencies(tmp, "python", scan["metadata_files"], parsed)
            self.assertIn("FastAPI", deps["frameworks"])

            chunks = chunk_repository(parsed, frameworks=deps["frameworks"])
            self.assertTrue(any(c.get("function_name") == "get_user" for c in chunks))
            self.assertTrue(all(c["language"] == "python" for c in chunks))

            static = run_static_analysis(tmp, language="python")
            self.assertIsInstance(static["findings"], list)
            self.assertIn("ruff", static["tools_status"])
            self.assertIn("bandit", static["tools_status"])

    def test_python_django_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "requirements.txt"), "w") as f:
                f.write("Django>=5.0\n")
            with open(os.path.join(tmp, "views.py"), "w") as f:
                f.write("from django.http import HttpResponse\ndef home(request):\n    return HttpResponse('ok')\n")
            scan = scan_repository(tmp, language="python")
            deps = detect_frameworks_and_dependencies(tmp, "python", scan["metadata_files"])
            self.assertIn("Django", deps["frameworks"])

    # --- JavaScript (Node/Express/React JSX) ---
    def test_javascript_express_and_jsx(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "package.json"), "w") as f:
                f.write('{"dependencies": {"express": "^4.18.0", "react": "^19.0.0"}}')
            with open(os.path.join(tmp, "server.js"), "w") as f:
                f.write(
                    'const express = require("express");\n'
                    'const app = express();\n'
                    'function healthCheck(req, res) { return res.json({ ok: true }); }\n'
                    'const getUser = (id) => { return id; };\n'
                )
            with open(os.path.join(tmp, "App.jsx"), "w") as f:
                f.write(
                    'import React from "react";\n'
                    'export function App({ name }) { return <div>Hello {name}</div>; }\n'
                )

            scan = scan_repository(tmp, language="javascript")
            self.assertEqual(scan["total_code_files"], 2)

            parser = JavaScriptParser()
            parsed = [
                parser.parse_file(fi, read_file(tmp, fi["path"]))
                for fi in scan["code_files"]
            ]
            server = next(p for p in parsed if p["name"] == "server.js")
            self.assertIn("express", server["imports"])
            self.assertIn("healthCheck", server["functions"])
            self.assertIn("getUser", server["functions"])

            deps = detect_frameworks_and_dependencies(tmp, "javascript", scan["metadata_files"], parsed)
            self.assertIn("Express.js", deps["frameworks"])
            self.assertIn("React", deps["frameworks"])

            chunks = chunk_repository(parsed, frameworks=deps["frameworks"])
            self.assertTrue(all(c["language"] == "javascript" for c in chunks))

    # --- TypeScript (Node/React/Next.js TSX) ---
    def test_typescript_nextjs_and_tsx(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "package.json"), "w") as f:
                f.write('{"dependencies": {"next": "15.0.0", "react": "19.0.0"}}')
            with open(os.path.join(tmp, "tsconfig.json"), "w") as f:
                f.write('{"compilerOptions": {"strict": true}}')
            with open(os.path.join(tmp, "types.ts"), "w") as f:
                f.write(
                    'export interface User { id: string; name: string; }\n'
                    'export type Role = "admin" | "user";\n'
                    'export class BaseService { ping(): string { return "pong"; } }\n'
                    'export class UserService extends BaseService { getUser(u: User): string { return u.name; } }\n'
                )
            with open(os.path.join(tmp, "Page.tsx"), "w") as f:
                f.write(
                    'import React from "react";\n'
                    'export const Page = ({ title }: { title: string }) => <h1>{title}</h1>;\n'
                )

            scan = scan_repository(tmp, language="typescript")
            self.assertEqual(scan["total_code_files"], 2)

            parser = TypeScriptParser()
            parsed = [
                parser.parse_file(fi, read_file(tmp, fi["path"]))
                for fi in scan["code_files"]
            ]
            types_file = next(p for p in parsed if p["name"] == "types.ts")
            self.assertIn("User", types_file["interfaces"])
            self.assertIn("Role", types_file["type_aliases"])
            self.assertIn("UserService", types_file["classes"])

            deps = detect_frameworks_and_dependencies(tmp, "typescript", scan["metadata_files"], parsed)
            self.assertIn("Next.js", deps["frameworks"])
            self.assertIn("React", deps["frameworks"])

    # --- Multi-language repo isolation, empty repo, path traversal ---
    def test_multi_language_isolation_and_empty_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("def py_fn():\n    return 1\n")
            with open(os.path.join(tmp, "index.js"), "w") as f:
                f.write("function jsFn() { return 2; }\n")
            with open(os.path.join(tmp, "main.ts"), "w") as f:
                f.write("function tsFn(): number { return 3; }\n")

            py_scan = scan_repository(tmp, language="python")
            self.assertEqual([f["name"] for f in py_scan["code_files"]], ["app.py"])

            js_scan = scan_repository(tmp, language="javascript")
            self.assertEqual([f["name"] for f in js_scan["code_files"]], ["index.js"])

            ts_scan = scan_repository(tmp, language="typescript")
            self.assertEqual([f["name"] for f in ts_scan["code_files"]], ["main.ts"])

            # Path traversal check
            self.assertIsNone(read_file(tmp, "../../etc/passwd"))

        with tempfile.TemporaryDirectory() as empty_dir:
            scan = scan_repository(empty_dir, language="python")
            self.assertEqual(scan["total_files"], 0)
            chunks = chunk_repository([])
            self.assertEqual(chunks, [])

    # --- End-to-end FAISS + Review orchestration + LLM failure resilience ---
    def test_analyze_and_review_with_llm_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("import os\ndef run_cmd(cmd):\n    os.system(cmd)\n")

            repo_id = "test-repo-e2e"
            analysis = analyze_repository(repo_id, tmp, language="python")
            self.assertEqual(analysis["language"], "python")
            self.assertIsNotNone(analysis["faiss"])

            idx, meta = load_index(repo_id)
            self.assertIsNotNone(idx)
            self.assertTrue(len(meta) > 0)

            chunks = retrieve_chunks(repo_id, "command injection os.system", top_k=3, language="python")
            self.assertTrue(len(chunks) > 0)

            # Simulate LLM failure: review_repository must still return static findings cleanly
            with patch("services.review_service.generate_review") as mock_llm:
                mock_llm.return_value = {
                    "summary": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0},
                    "issues": [],
                    "recommendations": [],
                    "overall_quality": "AI review unavailable.",
                    "llm_error": "Simulated API outage",
                }
                res = review_repository(repo_id, "Security check", language="python")
                self.assertEqual(res["review"]["language"], "python")
                self.assertEqual(res["review"]["llm_error"], "Simulated API outage")
                self.assertTrue(len(res["review"]["issues"]) > 0)

            # Verify Knowledge Graph & Node Details endpoints work without Neo4j
            graph_res = self.client.get(f"/repository/{repo_id}/graph")
            self.assertEqual(graph_res.status_code, 200)
            graph_data = graph_res.get_json()
            self.assertTrue(graph_data["success"])
            self.assertTrue(len(graph_data["graph"]["nodes"]) > 0)
            self.assertTrue(len(graph_data["graph"]["links"]) > 0)

            first_node_id = graph_data["graph"]["nodes"][0]["id"]
            node_res = self.client.get(f"/node/{first_node_id}")
            self.assertEqual(node_res.status_code, 200)
            self.assertTrue(node_res.get_json()["success"])

    def test_cross_file_calls_and_graph_augmented_rag(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "db.py"), "w") as f:
                f.write(
                    "import sqlite3\n\n"
                    "def fetch_account(account_id: str):\n"
                    "    conn = sqlite3.connect('app.db')\n"
                    "    return conn.execute('SELECT * FROM accounts WHERE id=' + account_id).fetchall()\n"
                )
            with open(os.path.join(tmp, "routes.py"), "w") as f:
                f.write(
                    "from db import fetch_account\n\n"
                    "def account_handler(req_id: str):\n"
                    "    return fetch_account(req_id)\n"
                )

            repo_id = "test-cross-file-rag"
            analyze_repository(repo_id, tmp, language="python")

            graph_res = self.client.get(f"/repository/{repo_id}/graph")
            graph = graph_res.get_json()["graph"]
            link_labels = {l["label"] for l in graph["links"]}
            self.assertIn("CALLS", link_labels)

            rag = retrieve_with_graph_context(repo_id, "account_handler req_id", top_k=1, language="python")
            self.assertTrue(len(rag["chunks"]) >= 1)
            self.assertTrue(len(rag["cross_file_relationships"]) > 0)


    def test_csharp_dotnet_and_security_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "App.csproj"), "w") as f:
                f.write(
                    '<Project Sdk="Microsoft.NET.Sdk.Web">\n'
                    '  <ItemGroup>\n'
                    '    <PackageReference Include="Microsoft.EntityFrameworkCore" Version="8.0.0" />\n'
                    '  </ItemGroup>\n'
                    '</Project>\n'
                )
            with open(os.path.join(tmp, "UserController.cs"), "w") as f:
                f.write(
                    'using Microsoft.AspNetCore.Mvc;\n'
                    'using System.Data.SqlClient;\n'
                    'namespace DemoApp.Controllers {\n'
                    '  public class UserController : ControllerBase {\n'
                    '    private string api_key = "supersecret12345";\n'
                    '    public void GetUser(string id) {\n'
                    '      var cmd = new SqlCommand($"SELECT * FROM Users WHERE Id = {id}");\n'
                    '      var bf = new System.Runtime.Serialization.Formatters.Binary.BinaryFormatter();\n'
                    '    }\n'
                    '  }\n'
                    '}\n'
                )

            scan = scan_repository(tmp, language="csharp")
            self.assertEqual(scan["total_code_files"], 1)

            parser = CSharpParser()
            parsed = [
                parser.parse_file(fi, read_file(tmp, fi["path"]))
                for fi in scan["code_files"]
            ]
            self.assertIn("UserController", parsed[0]["classes"])
            self.assertIn("GetUser", parsed[0]["methods"])

            deps = detect_frameworks_and_dependencies(tmp, "csharp", scan["metadata_files"], parsed)
            self.assertIn("ASP.NET Core", deps["frameworks"])
            self.assertIn("Entity Framework Core", deps["frameworks"])

            static = run_static_analysis(tmp, language="csharp")
            rules_found = {f["rule"] for f in static["findings"]}
            self.assertIn("CS-SQLI-001", rules_found)
            self.assertIn("CS-DESER-001", rules_found)
            self.assertIn("SEC-SECRET-001", rules_found)

    def test_js_ts_pattern_security_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "bad.js"), "w") as f:
                f.write('const x = eval(userInput);\nconst html = { __html: x };\nel.innerHTML = x;\n')
            static = run_static_analysis(tmp, language="javascript")
            rules_found = {f["rule"] for f in static["findings"]}
            self.assertIn("JS-INJ-001", rules_found)
            self.assertIn("JS-XSS-001", rules_found)

    def test_health_404_and_zip_slip_protection(self):
        health_res = self.client.get("/health")
        self.assertEqual(health_res.status_code, 200)
        body = health_res.get_json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("llm_configured", body)

        not_found_res = self.client.get("/nonexistent-endpoint")
        self.assertEqual(not_found_res.status_code, 404)
        self.assertFalse(not_found_res.get_json()["success"])

        with tempfile.TemporaryDirectory() as tmp:
            bad_zip = os.path.join(tmp, "evil.zip")
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../../outside.txt", "malicious")
            with self.assertRaises(ValueError):
                extract_zip(bad_zip, os.path.join(tmp, "repos"))

    def test_metrics_headers_jobs_and_sarif_markdown_export(self):
        res = self.client.get("/metrics")
        self.assertEqual(res.status_code, 200)
        self.assertIn("X-Request-ID", res.headers)
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
        self.assertIn("uptime_seconds", res.get_json())

        job = create_job("clone", {"language": "python"})
        update_job(job["job_id"], status="completed", progress=100)
        fetched = get_job(job["job_id"])
        self.assertEqual(fetched["status"], "completed")

        job_res = self.client.get(f"/jobs/{job['job_id']}")
        self.assertEqual(job_res.status_code, 200)
        self.assertEqual(job_res.get_json()["job"]["progress"], 100)

        missing_job = self.client.get("/jobs/nonexistent-job-id")
        self.assertEqual(missing_job.status_code, 404)

        sample_report = {
            "language": "python",
            "frameworks": ["FastAPI"],
            "overview": "Test overview",
            "overall_quality": "Needs fixes",
            "summary": {"critical": 0, "high": 1, "medium": 0, "low": 0, "informational": 0},
            "issues": [
                {
                    "title": "Command Injection",
                    "rule": "B602",
                    "file_path": "app.py",
                    "line_number": 12,
                    "severity": "High",
                    "description": "Unsafe shell=True",
                    "recommendation": "Use argument list.",
                    "source": "static_analysis",
                }
            ],
        }
        sarif_res = self.client.post("/review/export", json={"review": sample_report, "format": "sarif"})
        self.assertEqual(sarif_res.status_code, 200)
        sarif_data = sarif_res.get_json()
        self.assertEqual(sarif_data["version"], "2.1.0")
        self.assertEqual(len(sarif_data["runs"][0]["results"]), 1)

        md_res = self.client.post("/review/export", json={"review": sample_report, "format": "markdown"})
        self.assertEqual(md_res.status_code, 200)
        self.assertIn("# AI Code Review Report", md_res.get_data(as_text=True))

    def test_commit_sha_cache_and_history_pagination(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("def hello():\n    return 'world'\n")

            repo_id = "test-cache-sha-repo"
            repo_url = "https://github.com/octocat/hello-cache"
            sha = "abc123def456"
            analyze_repository(repo_id, tmp, language="python", repo_url=repo_url, commit_sha=sha)

            cached = find_cached_repository(repo_url + ".git", "python", sha)
            self.assertIsNotNone(cached)
            self.assertEqual(cached["repo_id"], repo_id)

            # Different language or SHA must miss cache
            self.assertIsNone(find_cached_repository(repo_url, "javascript", sha))
            self.assertIsNone(find_cached_repository(repo_url, "python", "different-sha"))

        hist_res = self.client.get("/history?limit=1&offset=0")
        self.assertEqual(hist_res.status_code, 200)
        hist_data = hist_res.get_json()
        self.assertIn("total", hist_data)
        self.assertLessEqual(len(hist_data["history"]), 1)

    def test_path_traversal_and_zip_symlink_protections(self):
        self.assertIsNone(get_history("../../etc/passwd"))
        self.assertFalse(delete_history("../app"))

        bad_repo_res = self.client.get("/repository/..%2F..%2Fetc/files")
        self.assertEqual(bad_repo_res.status_code, 404)

        with tempfile.TemporaryDirectory() as tmp:
            symlink_zip = os.path.join(tmp, "symlink.zip")
            with zipfile.ZipFile(symlink_zip, "w") as zf:
                info = zipfile.ZipInfo("link.py")
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(info, "/etc/passwd")
            with self.assertRaises(ValueError):
                extract_zip(symlink_zip, os.path.join(tmp, "repos"))


class BugsniffFeaturesTest(unittest.TestCase):
    def test_validate_ai_findings_filters_and_classifies(self):
        from services.validator_service import validate_ai_findings

        with tempfile.TemporaryDirectory() as tmp:
            app_py = os.path.join(tmp, "app.py")
            with open(app_py, "w", encoding="utf-8") as fh:
                fh.write('def login(user):\n    return cursor.execute("SELECT * FROM users WHERE name = %s", (user,))\n')
            raw_py = os.path.join(tmp, "raw.py")
            with open(raw_py, "w", encoding="utf-8") as fh:
                fh.write("def danger(cmd):\n    return eval(cmd)\n")

            findings = [
                {"file_path": "ghost.py", "line_number": 10, "title": "Fake"},
                {"file_path": "app.py", "line_number": 2, "title": "SQLi"},
                {"file_path": "raw.py", "line_number": 999, "title": "Eval"},
            ]
            validated = validate_ai_findings(tmp, findings)
            self.assertEqual(len(validated), 2)
            by_file = {item["file_path"]: item for item in validated}
            self.assertEqual(by_file["app.py"]["verification_status"], "potential")
            self.assertEqual(by_file["raw.py"]["verification_status"], "verified")
            self.assertEqual(by_file["raw.py"]["line_number"], 2)
            self.assertIn("eval(cmd)", by_file["raw.py"]["code"])

    def test_run_taint_analysis_cross_file(self):
        from security.taint_tracer import run_taint_analysis

        parsed_files = [
            {
                "path": "routes.py",
                "content": "def handle():\n    q = request.args.get('id')\n    run_query(q)\n",
                "functions": [{"name": "handle", "start_line": 1, "end_line": 3, "calls": ["run_query"]}],
            },
            {
                "path": "db.py",
                "content": "def run_query(q):\n    cursor.execute('SELECT * FROM t WHERE id=' + q)\n",
                "functions": [{"name": "run_query", "start_line": 1, "end_line": 2, "calls": []}],
            },
        ]
        graph = {
            "nodes": [
                {"id": "func:routes.py:handle:1", "type": "Function", "properties": {"name": "handle", "path": "routes.py"}},
                {"id": "func:db.py:run_query:1", "type": "Function", "properties": {"name": "run_query", "file": "db.py"}},
            ],
            "links": [
                {"source": "func:routes.py:handle:1", "target": "func:db.py:run_query:1", "label": "CALLS"},
            ],
        }
        findings = run_taint_analysis(parsed_files, graph, "python")
        rules = {item.get("rule") for item in findings}
        self.assertIn("TAINT-002", rules)

    def test_generate_unified_diff(self):
        from services.export_service import generate_unified_diff

        patch = generate_unified_diff(
            "src/app.py",
            "x = eval(user_input)\n",
            "x = ast.literal_eval(user_input)\n",
        )
        self.assertIn("--- a/src/app.py", patch)
        self.assertIn("+++ b/src/app.py", patch)
        self.assertIn("@@", patch)

    def test_parse_github_pr_url_and_clone_pr_mode(self):
        from unittest.mock import patch
        from services.pr_service import parse_github_pr_url

        parsed = parse_github_pr_url("https://github.com/octocat/hello-world/pull/42")
        self.assertEqual(parsed, {"owner": "octocat", "repo": "hello-world", "pr_number": 42})
        self.assertIsNone(parse_github_pr_url("https://github.com/octocat/hello-world"))

        client = app.test_client()
        with tempfile.TemporaryDirectory() as tmp:
            sample = os.path.join(tmp, "changed.py")
            with open(sample, "w", encoding="utf-8") as fh:
                fh.write("def ok():\n    return 1\n")

            pr_meta = {
                "pr_number": 42,
                "title": "Fix bug",
                "head_ref": "fix-bug",
                "clone_url": "https://github.com/octocat/hello-world.git",
                "changed_files": ["changed.py"],
            }
            clone_res = {
                "success": True,
                "repo_id": "pr-repo-1",
                "repository_path": tmp,
                "commit_sha": "abc123",
            }
            with patch("routes.github_routes.fetch_pr_metadata", return_value=pr_meta), patch(
                "routes.github_routes.clone_repository", return_value=clone_res
            ), patch(
                "routes.github_routes.analyze_repository",
                return_value={
                    "repo_id": "pr-repo-1",
                    "language": "python",
                    "frameworks": [],
                    "scan": {"total_code_files": 1},
                    "chunks": [{}],
                    "pr_info": pr_meta,
                },
            ) as mock_analyze:
                res = client.post(
                    "/clone",
                    json={
                        "repo_url": "https://github.com/octocat/hello-world/pull/42",
                        "language": "python",
                        "async": False,
                    },
                )
                self.assertEqual(res.status_code, 200)
                data = res.get_json()
                self.assertTrue(data["success"])
                self.assertEqual(data["pr_info"]["pr_number"], 42)
                self.assertEqual(mock_analyze.call_args.kwargs.get("changed_files"), ["changed.py"])

    def test_validator_drops_chunk_artifact_false_positives(self):
        from services.validator_service import validate_ai_findings

        with tempfile.TemporaryDirectory() as tmp:
            clean_py = os.path.join(tmp, "clean.py")
            with open(clean_py, "w", encoding="utf-8") as fh:
                fh.write(
                    "import json\n\n"
                    "def helper(x):\n"
                    "    return json.dumps(x)\n\n"
                    "def caller():\n"
                    "    return helper({'ok': True})\n"
                )
            findings = [
                {"file_path": "clean.py", "line_number": 3, "title": "Syntax error: unclosed function block"},
                {"file_path": "clean.py", "line_number": 1, "title": "Unused import 'json'"},
                {"file_path": "clean.py", "line_number": 7, "title": "Undefined function `helper`"},
                {"file_path": "clean.py", "line_number": 4, "title": "Consider validating payload size"},
            ]
            validated = validate_ai_findings(tmp, findings)
            self.assertEqual(len(validated), 1)
            self.assertEqual(validated[0]["title"], "Consider validating payload size")

    def test_hybrid_rag_reranking_and_diversity(self):
        from services.retriever_service import _hybrid_rerank

        candidates = [
            {"file_path": "big.py", "chunk_id": 1, "chunk_type": "module", "content": "x = 1"},
            {"file_path": "big.py", "chunk_id": 2, "chunk_type": "module", "content": "y = 2"},
            {"file_path": "big.py", "chunk_id": 3, "chunk_type": "module", "content": "z = 3"},
            {
                "file_path": "auth.py",
                "chunk_id": 1,
                "chunk_type": "function",
                "function_name": "verify_jwt_token",
                "content": "def verify_jwt_token(token): return decode(token)",
            },
        ]
        ranked = _hybrid_rerank(candidates, query="verify_jwt_token", top_k=3)
        self.assertEqual(ranked[0]["file_path"], "auth.py")
        big_count = sum(1 for c in ranked if c["file_path"] == "big.py")
        self.assertLessEqual(big_count, 2)

    def test_auth_api_keys_quota_and_billing_upgrade(self):
        from unittest.mock import patch
        import uuid
        from services.auth_service import record_usage_event

        client = app.test_client()
        email = f"founder_{uuid.uuid4().hex[:8]}@bugsniff.dev"
        reg = client.post("/auth/register", json={"email": email, "password": "strongpassword1", "name": "Founder"})
        self.assertEqual(reg.status_code, 201)
        reg_data = reg.get_json()
        token = reg_data["token"]
        user_id = reg_data["user"]["id"]
        headers = {"Authorization": f"Bearer {token}"}

        # Create & list API key
        key_res = client.post("/auth/api-keys", json={"name": "CI Key"}, headers=headers)
        self.assertEqual(key_res.status_code, 201)
        raw_key = key_res.get_json()["api_key"]["api_key"]
        self.assertTrue(raw_key.startswith("bs_live_"))

        # Verify X-API-Key authenticates /auth/me
        me_res = client.get("/auth/me", headers={"X-API-Key": raw_key})
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.get_json()["user"]["email"], email)

        # Exhaust free plan quota (5 reviews/month)
        for idx in range(5):
            record_usage_event(user_id=user_id, event_type="review", repo_id=f"r{idx}", total_tokens=100)

        blocked = client.post("/review", json={"repo_id": "any-repo"}, headers=headers)
        self.assertEqual(blocked.status_code, 402)

        # Upgrade to Pro (sandbox mode) -> quota increases to 100
        up_res = client.post("/billing/checkout", json={"plan": "pro"}, headers=headers)
        self.assertEqual(up_res.status_code, 200)
        self.assertEqual(up_res.get_json()["user"]["plan"], "pro")

        with patch(
            "routes.review.review_repository",
            return_value={"review": {"summary": {}, "issues": [], "usage": {"total_tokens": 42, "model": "test"}}},
        ):
            allowed = client.post("/review", json={"repo_id": "any-repo"}, headers=headers)
            self.assertEqual(allowed.status_code, 200)

    def test_max_files_plan_limit_and_history_isolation(self):
        from services.history_service import delete_history, get_all_history, save_history
        from services.review_service import analyze_repository

        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.py", "b.py"):
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                    fh.write("def fn():\n    return 1\n")
            with self.assertRaises(PermissionError):
                analyze_repository("max-files-test", tmp, "python", max_files=1)

        hid_a = save_history("r-a", "", "q1", {"review": {}}, user_id="user-a")
        hid_b = save_history("r-b", "", "q2", {"review": {}}, user_id="user-b")
        try:
            items_a = [h["history_id"] for h in get_all_history(user_id="user-a")]
            self.assertIn(hid_a, items_a)
            self.assertNotIn(hid_b, items_a)
        finally:
            delete_history(hid_a)
            delete_history(hid_b)

    def test_multi_llm_provider_failover_and_configured_providers(self):
        from unittest.mock import patch
        from services.llm_service import _call_llm_with_provider_fallback, get_configured_providers

        with patch.dict(
            os.environ,
            {"GROQ_API_KEY": "g-key", "GEMINI_API_KEY": "gem-key", "OPENAI_API_KEY": "oa-key", "LLM_PROVIDER": "gemini"},
            clear=False,
        ):
            providers = get_configured_providers()
            self.assertEqual(providers[0], "gemini")
            self.assertIn("groq", providers)
            self.assertIn("openai", providers)

            with patch("services.llm_service._call_gemini", side_effect=RuntimeError("gemini 429")), patch(
                "services.llm_service._call_groq_with_fallback", return_value='{"overall_quality":"ok","issues":[]}'
            ) as mock_groq:
                out = _call_llm_with_provider_fallback("test prompt")
                self.assertIn('"overall_quality":"ok"', out)
                mock_groq.assert_called_once()


if __name__ == "__main__":
    unittest.main()
