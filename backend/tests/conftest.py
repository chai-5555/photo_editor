import os
import shutil
import tempfile
from pathlib import Path

_test_dir = tempfile.mkdtemp(prefix="photolab-test-")

os.environ["PHOTOLAB_DB_PATH"] = str(Path(_test_dir) / "photolab-test.db")
os.environ["PHOTOLAB_RATE_LIMIT_DISABLED"] = "1"
os.environ["PHOTOLAB_COOKIE_SECURE"] = "0"


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_test_dir, ignore_errors=True)
