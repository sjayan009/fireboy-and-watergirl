"""Shared set-up for the env tests: the server must be built from the current
sources. `server` rebuilds engine/dist when envserver.js is older than any
engine/src/bot/*.ts; it builds nothing otherwise."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

BOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fbwg_env import ROOT, SERVER  # noqa: E402

# The training tests need torch and onnx (requirements-train.txt); CI installs
# only requirements.txt, so they are not collected without torch.
collect_ignore_glob = [] if importlib.util.find_spec("torch") else [
    "test_ppo*.py", "test_export*.py", "test_selfplay*.py", "test_train*.py", "test_procvec*.py",
    "test_route_aux*.py"]


def _stale() -> bool:
    if not SERVER.exists():
        return True
    built = SERVER.stat().st_mtime
    return any(p.stat().st_mtime > built for p in (ROOT / "engine" / "src" / "bot").glob("*.ts"))


@pytest.fixture(scope="session")
def server() -> Path:
    if _stale():
        npm = "npm.cmd" if sys.platform == "win32" else "npm"
        out = subprocess.run([npm, "--prefix", str(ROOT / "engine"), "run", "build"], capture_output=True, text=True)
        if out.returncode != 0:
            # tsc still emits on type errors (another file's, say); fail only if nothing fresh came out.
            if _stale():
                pytest.fail("engine build failed:\n" + (out.stdout + out.stderr)[-2000:])
            warnings.warn("engine build reported errors:\n" + (out.stdout + out.stderr)[-1000:])
    return SERVER


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: the whole-game checks and the 1,000-episode run (on by default; "
                                       "-m 'not slow' skips them)")
