import os


def read_file(repo_path, relative_path):
    """
    Read a text file from a repository safely (prevents path traversal).
    """

    abs_repo = os.path.abspath(repo_path)
    file_path = os.path.abspath(os.path.join(abs_repo, relative_path))

    if not file_path.startswith(abs_repo + os.sep):
        return None

    if not os.path.isfile(file_path):
        return None

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except (UnicodeDecodeError, OSError):
        return None