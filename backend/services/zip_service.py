"""Safe ZIP upload and extraction service with Zip-Slip protection."""

import os
import shutil
import stat
import uuid
import zipfile
from werkzeug.utils import secure_filename

from config import UPLOAD_FOLDER


def save_zip(file) -> str:
    """Save an uploaded ZIP file with a unique prefix."""
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    safe_name = secure_filename(file.filename) or "archive.zip"
    filepath = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4()}_{safe_name}")
    file.save(filepath)
    return filepath


def extract_zip(zip_path: str, repo_folder: str) -> tuple[str, str]:
    """Safely extract a ZIP into a unique repository directory (prevents Zip-Slip)."""
    os.makedirs(repo_folder, exist_ok=True)
    repo_id = str(uuid.uuid4())
    repo_path = os.path.join(repo_folder, repo_id)
    os.makedirs(repo_path, exist_ok=True)
    abs_repo = os.path.abspath(repo_path)

    try:
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            for member in zip_ref.infolist():
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ValueError(f"Symlink entries are not permitted in ZIP archive: {member.filename}")
                target_path = os.path.abspath(os.path.join(abs_repo, member.filename))
                if target_path != abs_repo and not target_path.startswith(abs_repo + os.sep):
                    raise ValueError(f"Unsafe path detected in ZIP archive: {member.filename}")
                zip_ref.extract(member, abs_repo)

        normalize_repository(repo_path)
        return repo_id, repo_path
    except Exception:
        shutil.rmtree(repo_path, ignore_errors=True)
        raise


def normalize_repository(repo_path: str) -> None:
    """Flatten single top-level directory common in GitHub ZIP downloads."""
    items = os.listdir(repo_path)
    if len(items) != 1:
        return

    first_item = os.path.join(repo_path, items[0])
    if not os.path.isdir(first_item):
        return

    for item in os.listdir(first_item):
        shutil.move(os.path.join(first_item, item), os.path.join(repo_path, item))
    shutil.rmtree(first_item)
