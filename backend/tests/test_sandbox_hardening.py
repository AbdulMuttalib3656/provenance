"""Sandbox: credential scrubbing and process cleanup."""
import sys
import time

import pytest

from provenance.security.sandbox import run_isolated_command, sanitize_environment


def test_credential_like_variables_are_removed():
    dirty = {
        "PATH": "/usr/bin",
        "CUSTOM_VAR": "ok",
        "GEMINI_API_KEY": "x",
        "SECRET_KEY": "x",
        "DB_PASSWORD": "x",
        "AWS_SESSION_TOKEN": "x",
        "DATABASE_URL": "postgres://u:p@h/db",
        "SENTRY_DSN": "x",
        "GOOGLE_APPLICATION_CREDENTIALS": "/k.json",
    }
    clean = sanitize_environment(dirty)
    assert set(clean) == {"PATH", "CUSTOM_VAR"}


@pytest.mark.skipif(sys.platform == "win32", reason="Windows already kills the tree with taskkill /T")
def test_timeout_kills_grandchildren(tmp_path):
    flag = tmp_path / "survived"
    child = (
        "import subprocess, sys; "
        f"subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3); open({str(flag)!r}, \"w\").write(\"x\")']); "
        "import time; time.sleep(30)"
    )
    with pytest.raises(TimeoutError):
        run_isolated_command([sys.executable, "-c", child], cwd=tmp_path, timeout_s=1)
    time.sleep(4)
    assert not flag.exists()
