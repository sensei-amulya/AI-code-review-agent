"""Flask application entrypoint with production middleware, telemetry, and error handlers."""

from collections import defaultdict, deque
import logging
import os
import threading
import time
import uuid
from flask import Flask, g, jsonify, request
from flask_cors import CORS

from config import (
    AUTH_REQUIRED,
    AUTH_SECRET,
    CORS_ORIGINS,
    FLASK_DEBUG,
    HISTORY_FOLDER,
    HOST,
    INDEX_FOLDER,
    MAX_UPLOAD_MB,
    PORT,
    RATE_LIMIT_RPM,
    STRIPE_SECRET_KEY,
)
from routes.auth_routes import auth_bp
from routes.github_routes import github_bp
from routes.history import history_bp
from routes.repository import repository_bp
from routes.review import review_bp
from routes.upload import upload_bp
from services.auth_service import resolve_request_user
from services.llm_service import get_configured_providers
from services.neo4j_service import driver

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
if AUTH_REQUIRED and AUTH_SECRET == "bugsniff-dev-secret-change-in-production":
    logger.warning("AUTH_REQUIRED is enabled with the default dev AUTH_SECRET; set AUTH_SECRET in production.")

_START_TIME = time.time()
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

CORS(app, resources={r"/*": {"origins": CORS_ORIGINS}})

app.register_blueprint(upload_bp)
app.register_blueprint(repository_bp)
app.register_blueprint(github_bp)
app.register_blueprint(review_bp)
app.register_blueprint(history_bp)
app.register_blueprint(auth_bp)


@app.before_request
def _start_request_timer():
    g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    g.start_time = time.perf_counter()
    g.current_user = resolve_request_user()

    if app.config.get("TESTING") or request.path in {"/health", "/"} or RATE_LIMIT_RPM <= 0:
        return None

    client_ip = request.remote_addr or "unknown"
    now = time.time()
    window_start = now - 60.0
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_RPM:
            retry_after = max(1, int(60 - (now - bucket[0])))
            return (
                jsonify({"success": False, "message": "Rate limit exceeded. Please retry later."}),
                429,
                {"Retry-After": str(retry_after)},
            )
        bucket.append(now)
        g.rate_remaining = RATE_LIMIT_RPM - len(bucket)
    return None


@app.after_request
def _add_headers_and_log(response):
    duration_ms = round((time.perf_counter() - getattr(g, "start_time", time.perf_counter())) * 1000, 2)
    req_id = getattr(g, "request_id", "-")
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if hasattr(g, "rate_remaining"):
        response.headers["X-RateLimit-Remaining"] = str(g.rate_remaining)
    logger.info("%s %s %s %.2fms [req=%s]", request.method, request.path, response.status_code, duration_ms, req_id)
    return response


@app.route("/")
def home():
    return jsonify({"message": "AI Code Review Agent Backend Running", "status": "ok"})


@app.route("/health", methods=["GET"])
def health():
    neo4j_ok = False
    try:
        driver.verify_connectivity()
        neo4j_ok = True
    except Exception:
        neo4j_ok = False

    providers = get_configured_providers()
    return (
        jsonify(
            {
                "status": "ok",
                "neo4j_connected": neo4j_ok,
                "llm_configured": bool(providers),
                "llm_providers": providers,
                "auth_required": AUTH_REQUIRED,
                "stripe_configured": bool(STRIPE_SECRET_KEY),
            }
        ),
        200,
    )


@app.route("/metrics", methods=["GET"])
def metrics():
    indexed_repos = (
        len([f for f in os.listdir(INDEX_FOLDER) if f.endswith(".index")])
        if os.path.isdir(INDEX_FOLDER)
        else 0
    )
    saved_reviews = (
        len([f for f in os.listdir(HISTORY_FOLDER) if f.endswith(".json")])
        if os.path.isdir(HISTORY_FOLDER)
        else 0
    )
    return (
        jsonify(
            {
                "uptime_seconds": round(time.time() - _START_TIME, 1),
                "indexed_repositories": indexed_repos,
                "saved_reviews": saved_reviews,
            }
        ),
        200,
    )


@app.errorhandler(404)
def not_found(_err):
    return jsonify({"success": False, "message": "Endpoint not found."}), 404


@app.errorhandler(413)
def payload_too_large(_err):
    return (
        jsonify(
            {
                "success": False,
                "message": f"Uploaded archive exceeds maximum allowed size of {MAX_UPLOAD_MB} MB.",
            }
        ),
        413,
    )


@app.errorhandler(500)
def internal_error(err):
    logger.exception("Unhandled server error: %s", err)
    return jsonify({"success": False, "message": "Internal server error."}), 500


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=FLASK_DEBUG)
