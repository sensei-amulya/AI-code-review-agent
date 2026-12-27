"""Thread-safe, path-traversal-safe review history persistence."""

from datetime import datetime
import json
import logging
import os
import re
import uuid

from config import HISTORY_FOLDER

logger = logging.getLogger(__name__)
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _safe_history_path(history_id: str) -> str | None:
    """Resolve history JSON path safely inside HISTORY_FOLDER."""
    if not history_id or not _SAFE_ID_RE.match(history_id):
        return None
    abs_root = os.path.abspath(HISTORY_FOLDER)
    target = os.path.abspath(os.path.join(abs_root, f"{history_id}.json"))
    if not target.startswith(abs_root + os.sep):
        return None
    return target


def save_history(
    repo_id: str,
    repo_path: str,
    query: str,
    review: dict,
    user_id: str | None = None,
) -> str:
    """Persist a review history entry atomically."""
    os.makedirs(HISTORY_FOLDER, exist_ok=True)
    history_id = str(uuid.uuid4())
    history = {
        "history_id": history_id,
        "repo_id": repo_id,
        "repo_path": repo_path,
        "query": query,
        "user_id": user_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "review": review,
    }

    target = os.path.join(HISTORY_FOLDER, f"{history_id}.json")
    tmp_path = f"{target}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    os.replace(tmp_path, target)

    return history_id


def get_all_history(user_id: str | None = None) -> list[dict]:
    """Return all valid review history records sorted newest-first, optionally filtered by user_id."""
    if not os.path.isdir(HISTORY_FOLDER):
        return []

    histories: list[dict] = []
    for file in os.listdir(HISTORY_FOLDER):
        if not file.endswith(".json"):
            continue
        full_path = os.path.join(HISTORY_FOLDER, file)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                item = json.load(f)
            if user_id and item.get("user_id") and item.get("user_id") != user_id:
                continue
            histories.append(item)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Skipping unreadable history file %s: %s", file, exc)

    histories.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return histories


def get_history(history_id: str) -> dict | None:
    """Load a single history record by validated ID."""
    path = _safe_history_path(history_id)
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def delete_history(history_id: str) -> bool:
    """Delete a single history record by validated ID."""
    path = _safe_history_path(history_id)
    if path and os.path.isfile(path):
        os.remove(path)
        return True
    return False


def clear_history() -> bool:
    """Delete all saved history JSON files."""
    if not os.path.isdir(HISTORY_FOLDER):
        return True
    for file in os.listdir(HISTORY_FOLDER):
        if file.endswith(".json"):
            os.remove(os.path.join(HISTORY_FOLDER, file))
    return True
