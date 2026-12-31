from __future__ import annotations

import os
import tempfile
from pathlib import Path

# A folder of its own per run, so runs can go side by side.
TEST_DB = Path(tempfile.mkdtemp(prefix="supplymind-tests-")) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["ENVIRONMENT"] = "test"
os.environ["KNOWLEDGE_INDEXING"] = "false"  # would download the embedding model
os.environ["JWT_SECRET_KEY"] = "test-only-secret-that-is-at-least-32-bytes-long"


def pytest_sessionfinish() -> None:
    from backend.db import engine

    engine.dispose()
    TEST_DB.unlink(missing_ok=True)
    TEST_DB.parent.rmdir()
