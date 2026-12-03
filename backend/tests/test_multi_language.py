"""Comprehensive multi-language test suite for AI Code Review Agent."""

import os
import sys
import tempfile
import unittest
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
from services.chunk_service import chunk_repository
from services.embedding_service import generate_embeddings
from services.faiss_service import create_index, load_index
from services.file_service import read_file
from services.repository_scanner import scan_repository
from services.retriever_service import retrieve_chunks, retrieve_with_graph_context
from services.review_service import analyze_repository, review_repository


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


if __name__ == "__main__":
    unittest.main()
