"""Multi-tenant authentication, API keys, usage metering, and billing plans backed by SQLite."""

import base64
from contextlib import contextmanager
from datetime import UTC, datetime
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid

from flask import request
from werkzeug.security import check_password_hash, generate_password_hash

from config import AUTH_REQUIRED, AUTH_SECRET, DB_PATH

PLANS: dict[str, dict] = {
    "free": {
        "id": "free",
        "name": "Starter",
        "price_monthly_usd": 0,
        "reviews_per_month": 5,
        "max_files_per_repo": 200,
        "max_api_keys": 1,
        "features": [
            "5 AI + static security reviews / month",
            "Python, JS, TS & C# (.NET) support",
            "Knowledge Graph & SARIF/MD/Patch export",
        ],
    },
    "pro": {
        "id": "pro",
        "name": "Pro",
        "price_monthly_usd": 29,
        "reviews_per_month": 100,
        "max_files_per_repo": 2500,
        "max_api_keys": 5,
        "features": [
            "100 AI + static security reviews / month",
            "GitHub PR diff-only mode & taint tracing",
            "5 CI/CD API keys & priority queue",
        ],
    },
    "team": {
        "id": "team",
        "name": "Team",
        "price_monthly_usd": 99,
        "reviews_per_month": 1000,
        "max_files_per_repo": 10000,
        "max_api_keys": 25,
        "features": [
            "1,000 AI + static security reviews / month",
            "Unlimited team repositories & custom rules",
            "25 CI/CD API keys & dedicated support",
        ],
    },
}

_TOKEN_TTL_SECONDS = 7 * 24 * 3600


@contextmanager
def _get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create SQLite tables for users, API keys, and usage metering."""
    with _get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'free',
                stripe_customer_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS api_keys (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                key_prefix TEXT NOT NULL,
                key_hash TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL,
                last_used_at TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                repo_id TEXT,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                model TEXT,
                month_key TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE INDEX IF NOT EXISTS idx_usage_user_month ON usage_events(user_id, month_key);
            """
        )


init_db()


def _current_month_key() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def _b64_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64_decode(val: str) -> bytes:
    padding = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode(val + padding)


def issue_token(user_id: str, email: str) -> str:
    """Issue an HMAC-SHA256 signed bearer token."""
    payload = {
        "sub": user_id,
        "email": email,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    encoded = _b64_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64_encode(sig)}"


def verify_token(token: str) -> dict | None:
    """Verify signature and expiration of a bearer token."""
    if not token or "." not in token:
        return None
    try:
        encoded, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            AUTH_SECRET.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64_decode(sig_b64), expected_sig):
            return None
        payload = json.loads(_b64_decode(encoded).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def _row_to_user(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    plan_id = row["plan"] if row["plan"] in PLANS else "free"
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "plan": plan_id,
        "plan_details": PLANS[plan_id],
        "stripe_customer_id": row["stripe_customer_id"],
        "created_at": row["created_at"],
    }


def register_user(email: str, password: str, name: str = "") -> tuple[dict, str]:
    """Create a new user on the free plan and return (user, token)."""
    clean_email = (email or "").strip().lower()
    if not clean_email or "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise ValueError("Please provide a valid email address.")
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")

    user_id = f"usr_{uuid.uuid4().hex[:16]}"
    now_iso = datetime.now(UTC).isoformat()
    pw_hash = generate_password_hash(password)

    with _get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        conn.execute(
            "INSERT INTO users (id, email, name, password_hash, plan, created_at) VALUES (?, ?, ?, ?, 'free', ?)",
            (user_id, clean_email, (name or "").strip()[:80], pw_hash, now_iso),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    user = _row_to_user(row)
    return user, issue_token(user_id, clean_email)


def login_user(email: str, password: str) -> tuple[dict, str]:
    """Authenticate an existing user and return (user, token)."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        raise ValueError("Email and password are required.")

    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()

    if row is None or not check_password_hash(row["password_hash"], password):
        raise ValueError("Invalid email or password.")

    user = _row_to_user(row)
    return user, issue_token(user["id"], user["email"])


def get_user_by_id(user_id: str) -> dict | None:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row)


def _hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def create_api_key(user_id: str, name: str = "CI / CLI Key") -> dict:
    """Create a new API key for a user, enforcing plan key limits."""
    user = get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found.")
    max_keys = user["plan_details"]["max_api_keys"]

    with _get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM api_keys WHERE user_id = ?", (user_id,)).fetchone()[0]
        if count >= max_keys:
            raise ValueError(
                f"Your {user['plan_details']['name']} plan allows up to {max_keys} API key(s). Upgrade to add more."
            )
        raw_key = f"bs_live_{secrets.token_urlsafe(24)}"
        key_id = f"key_{uuid.uuid4().hex[:12]}"
        prefix = f"{raw_key[:14]}..."
        now_iso = datetime.now(UTC).isoformat()
        conn.execute(
            "INSERT INTO api_keys (id, user_id, name, key_prefix, key_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (key_id, user_id, (name or "CI / CLI Key").strip()[:60], prefix, _hash_api_key(raw_key), now_iso),
        )

    return {
        "id": key_id,
        "name": (name or "CI / CLI Key").strip()[:60],
        "key_prefix": prefix,
        "api_key": raw_key,
        "created_at": now_iso,
    }


def list_api_keys(user_id: str) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, key_prefix, created_at, last_used_at FROM api_keys WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_api_key(user_id: str, key_id: str) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM api_keys WHERE id = ? AND user_id = ?", (key_id, user_id))
        return cur.rowcount > 0


def resolve_request_user() -> dict | None:
    """Resolve authenticated user from Authorization Bearer token or X-API-Key header."""
    auth_header = request.headers.get("Authorization", "").strip()
    api_key_header = request.headers.get("X-API-Key", "").strip()

    token = ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()

    if token.startswith("bs_live_"):
        api_key_header = token
        token = ""

    if token:
        payload = verify_token(token)
        if payload and payload.get("sub"):
            return get_user_by_id(payload["sub"])

    if api_key_header:
        key_hash = _hash_api_key(api_key_header)
        with _get_conn() as conn:
            row = conn.execute(
                "SELECT u.* FROM api_keys k JOIN users u ON k.user_id = u.id WHERE k.key_hash = ?",
                (key_hash,),
            ).fetchone()
            if row is not None:
                conn.execute(
                    "UPDATE api_keys SET last_used_at = ? WHERE key_hash = ?",
                    (datetime.now(UTC).isoformat(), key_hash),
                )
                return _row_to_user(row)

    return None


def get_monthly_usage(user_id: str) -> dict:
    """Return current-month review count, scan count, and LLM tokens used."""
    month_key = _current_month_key()
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT event_type, COUNT(*) AS cnt, COALESCE(SUM(total_tokens), 0) AS toks "
            "FROM usage_events WHERE user_id = ? AND month_key = ? GROUP BY event_type",
            (user_id, month_key),
        ).fetchall()

    counts = {r["event_type"]: int(r["cnt"]) for r in rows}
    tokens = sum(int(r["toks"]) for r in rows)
    return {
        "month": month_key,
        "reviews_used": counts.get("review", 0),
        "scans_used": counts.get("scan", 0),
        "tokens_used": tokens,
    }


def check_review_quota(user: dict | None) -> tuple[bool, dict]:
    """Check whether the user (or anonymous request) is within monthly review quota."""
    if user is None:
        if AUTH_REQUIRED:
            return False, {
                "status_code": 401,
                "message": "Authentication required. Please sign in or pass an X-API-Key header.",
            }
        return True, {"mode": "anonymous"}

    usage = get_monthly_usage(user["id"])
    limit = user["plan_details"]["reviews_per_month"]
    if usage["reviews_used"] >= limit:
        return False, {
            "status_code": 402,
            "message": (
                f"Monthly review quota reached ({usage['reviews_used']}/{limit} on "
                f"{user['plan_details']['name']} plan). Upgrade to Pro or Team to continue."
            ),
            "usage": usage,
            "limit": limit,
        }
    return True, {"mode": "metered", "usage": usage, "limit": limit}


def record_usage_event(
    user_id: str | None,
    event_type: str,
    repo_id: str = "",
    total_tokens: int = 0,
    model: str = "",
) -> None:
    """Persist a metered usage event for a signed-in user."""
    if not user_id:
        return
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO usage_events (user_id, event_type, repo_id, total_tokens, model, month_key, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                event_type,
                repo_id,
                int(total_tokens or 0),
                model or "",
                _current_month_key(),
                datetime.now(UTC).isoformat(),
            ),
        )


def upgrade_user_plan(user_id: str, plan_id: str, stripe_customer_id: str | None = None) -> dict:
    """Upgrade or switch a user's subscription plan."""
    if plan_id not in PLANS:
        raise ValueError(f"Unknown plan '{plan_id}'.")
    with _get_conn() as conn:
        if stripe_customer_id:
            conn.execute(
                "UPDATE users SET plan = ?, stripe_customer_id = ? WHERE id = ?",
                (plan_id, stripe_customer_id, user_id),
            )
        else:
            conn.execute("UPDATE users SET plan = ? WHERE id = ?", (plan_id, user_id))
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    user = _row_to_user(row)
    if not user:
        raise ValueError("User not found.")
    return user
