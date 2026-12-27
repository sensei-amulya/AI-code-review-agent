"""Application configuration loaded from environment variables with safe defaults."""

import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORAGE_FOLDER = os.path.join(BASE_DIR, "storage")
UPLOAD_FOLDER = os.path.join(STORAGE_FOLDER, "uploads")
REPO_FOLDER = os.path.join(STORAGE_FOLDER, "repos")
INDEX_FOLDER = os.path.join(STORAGE_FOLDER, "indexes")
HISTORY_FOLDER = os.path.join(STORAGE_FOLDER, "history")

for _folder in (STORAGE_FOLDER, UPLOAD_FOLDER, REPO_FOLDER, INDEX_FOLDER, HISTORY_FOLDER):
    os.makedirs(_folder, exist_ok=True)

# Server & Security Configuration
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "5000"))
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() in {"1", "true", "yes"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
RATE_LIMIT_RPM = int(os.getenv("RATE_LIMIT_RPM", "120"))
AUTH_REQUIRED = os.getenv("AUTH_REQUIRED", "false").strip().lower() in {"1", "true", "yes"}
AUTH_SECRET = os.getenv("AUTH_SECRET", "bugsniff-dev-secret-change-in-production")
DB_PATH = os.getenv("DB_PATH", os.path.join(STORAGE_FOLDER, "bugsniff.db"))
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

_raw_origins = os.getenv("CORS_ORIGINS", "*")
CORS_ORIGINS = (
    "*" if _raw_origins.strip() == "*" else [o.strip() for o in _raw_origins.split(",") if o.strip()]
)

# Neo4j Configuration
NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "12345678")
