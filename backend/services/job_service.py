"""Thread-safe, disk-backed background job queue for repository analysis."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
import threading
import time
import uuid

from config import STORAGE_FOLDER

logger = logging.getLogger(__name__)

JOBS_FOLDER = os.path.join(STORAGE_FOLDER, "jobs")
os.makedirs(JOBS_FOLDER, exist_ok=True)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="repo-worker")
_lock = threading.Lock()


def _job_path(job_id: str) -> str:
    safe_id = os.path.basename(job_id)
    return os.path.join(JOBS_FOLDER, f"{safe_id}.json")


def _write_job(job: dict) -> None:
    os.makedirs(JOBS_FOLDER, exist_ok=True)
    path = _job_path(job["job_id"])
    tmp_path = f"{path}.tmp"
    with _lock:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(job, f, indent=2)
        os.replace(tmp_path, path)


def create_job(job_type: str, metadata: dict | None = None) -> dict:
    """Initialize a queued job record on disk."""
    job = {
        "job_id": str(uuid.uuid4()),
        "type": job_type,
        "status": "queued",
        "stage": "queued",
        "progress": 0,
        "message": "Job queued.",
        "created_at": time.time(),
        "updated_at": time.time(),
        "metadata": metadata or {},
        "result": None,
        "error": None,
    }
    _write_job(job)
    return job


def update_job(job_id: str, **fields) -> dict | None:
    """Update fields on an existing job record."""
    job = get_job(job_id)
    if not job:
        return None
    job.update(fields)
    job["updated_at"] = time.time()
    _write_job(job)
    return job


def get_job(job_id: str) -> dict | None:
    """Read a job record from disk."""
    path = _job_path(job_id)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def submit_job(job_id: str, fn, *args, **kwargs) -> None:
    """Submit a callable to run asynchronously in the worker pool."""

    def _runner():
        try:
            update_job(job_id, status="running", stage="starting", progress=5, message="Starting job...")
            result = fn(job_id, *args, **kwargs)
            update_job(
                job_id,
                status="completed",
                stage="completed",
                progress=100,
                message="Completed successfully.",
                result=result,
            )
        except Exception as exc:
            logger.exception("Background job %s failed: %s", job_id, exc)
            update_job(
                job_id,
                status="failed",
                stage="failed",
                progress=100,
                message=str(exc),
                error=str(exc),
            )

    _executor.submit(_runner)
