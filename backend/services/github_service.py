"""Safe shallow GitHub repository cloning service."""

import os
import shutil
import uuid
from git import Repo

from config import REPO_FOLDER


def clone_repository(repo_url: str, branch: str | None = None) -> dict:
    """Shallow-clone a public GitHub repository without interactive credential prompts."""
    repo_id = str(uuid.uuid4())
    repo_path = os.path.join(REPO_FOLDER, repo_id)

    try:
        repo_name = repo_url.rstrip("/").split("/")[-1].removesuffix(".git")
        clone_kwargs = {"depth": 1, "env": {"GIT_TERMINAL_PROMPT": "0"}}
        if branch:
            clone_kwargs["branch"] = branch
        repo = Repo.clone_from(repo_url, repo_path, **clone_kwargs)
        commit_sha = repo.head.commit.hexsha if repo.head.is_valid() else None
        return {
            "success": True,
            "repo_id": repo_id,
            "message": "Repository cloned successfully.",
            "repository_name": repo_name,
            "repository_path": repo_path,
            "commit_sha": commit_sha,
        }
    except Exception as exc:
        shutil.rmtree(repo_path, ignore_errors=True)
        return {
            "success": False,
            "message": f"Failed to clone repository: {exc}",
        }
