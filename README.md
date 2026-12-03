# AI Code Review Agent

A multi-language AI-powered code review and security analysis platform supporting **Python**, **JavaScript**, **TypeScript**, and **C# (.NET)** repositories.

It combines language-specific AST/Tree-sitter parsing, structural code chunking, FAISS vector retrieval (RAG), Neo4j knowledge graph modeling, static analysis & dependency scanners, and LLM-based OWASP Top 10 review.

---

## Supported Languages & Frameworks

| Language | Extensions | Supported Project Types / Frameworks |
| :--- | :--- | :--- |
| **Python** | `.py` | Standard Python, Django, Flask, FastAPI |
| **JavaScript** | `.js`, `.jsx`, `.mjs`, `.cjs` | Node.js, Express.js, React, Standard JS |
| **TypeScript** | `.ts`, `.tsx`, `.mts`, `.cts` | Node.js, Express.js, React, Next.js, Standard TS |
| **C# (.NET)** | `.cs`, `.razor`, `.cshtml` | ASP.NET Core, Blazor, Entity Framework Core, Standard .NET |

Language selection is **mandatory** before starting a review.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 19, Vite, Tailwind CSS v4, React Router, `react-force-graph-2d`.
- **Backend (`backend/`)**: Flask API with:
  - `detectors/`: `language_validator.py`, `framework_detector.py`
  - `parsers/`: `python_parser.py` (Python `ast`), `javascript_parser.py` & `typescript_parser.py` (Tree-sitter)
  - `analyzers/`: `factory.py` (`get_analyzer(language)`), language-specific analyzers
  - `security/`: `ruff`, `bandit`, `pip-audit`, `eslint`, `npm audit`, `semgrep` integrations
  - `services/`: `repository_scanner.py`, `chunk_service.py`, `embedding_service.py` (`all-MiniLM-L6-v2`), `faiss_service.py`, `retriever_service.py`, `neo4j_service.py`, `llm_service.py` (Groq), `review_service.py`

---

## Environment Variables

Create `backend/.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Neo4j defaults in `backend/config.py`:
- `NEO4J_URI = "neo4j://127.0.0.1:7687"`
- `NEO4J_USER = "neo4j"`
- `NEO4J_PASSWORD = "12345678"`

> Note: If Neo4j is not running locally, the backend gracefully degrades and continues analysis without failing.

---

## Installation & Setup

### 1. Backend

```bash
cd AI-code-review-agent
.venv/bin/python -m pip install -r backend/requirements.txt
```

### 2. Frontend

```bash
cd AI-code-review-agent/frontend
npm install
```

### 3. Static Analysis Tool Requirements

- **Built-in OWASP Security Checks**: Always active across all 4 languages (`security_checks`: hardcoded secrets, weak crypto, disabled TLS verification, SQL injection, command injection, unsafe deserialization, XSS/XXE).
- **Python**: `ruff`, `bandit`, `pip-audit` (installed via `backend/requirements.txt`)
- **JavaScript / TypeScript**: `eslint` (global or project-local `node_modules/.bin/eslint`), `npm` (for `npm audit`)
- **Cross-language (optional)**: `semgrep`

Missing optional scanners are reported in `static_tools_status` without failing the review.

---

## Running the Application

### Start Backend (Flask on port 5000)

```bash
cd AI-code-review-agent/backend
../.venv/bin/python app.py
```

### Start Frontend (Vite on port 5173)

```bash
cd AI-code-review-agent/frontend
npm run dev
```

Open `http://localhost:5173/` in your browser.

---

## How to Run a Code Review

1. Open the **Upload Repository** page (`/`).
2. Enter a **GitHub Repository URL** or upload a **ZIP** file.
3. **Select Programming Language** (`Python`, `JavaScript`, or `TypeScript`).
4. Click **Start Code Review**.
5. Navigate to **Report** (`/report`) for combined static analysis + AI findings, or **Knowledge Graph** (`/graph`) to explore code relationships.

---

## Running Backend Tests

```bash
AI-code-review-agent/.venv/bin/python -m unittest discover -s AI-code-review-agent/backend/tests -v
```
