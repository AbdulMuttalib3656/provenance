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
    # Scripts live in files so no path ends up nested inside quoted source.
    grandchild = tmp_path / "grandchild.py"
    grandchild.write_text(
        "import sys, time\ntime.sleep(3)\nopen(sys.argv[1], 'w').write('x')\n", encoding="utf-8"
    )
    child = tmp_path / "child.py"
    child.write_text(
        "import subprocess, sys, time\n"
        "subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2]])\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    with pytest.raises(TimeoutError):
        run_isolated_command(
            [sys.executable, str(child), str(grandchild), str(flag)], cwd=tmp_path, timeout_s=1
        )
    time.sleep(4)
    assert not flag.exists()
