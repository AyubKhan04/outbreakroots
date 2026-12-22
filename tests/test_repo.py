"""Checks that keep the repository inside GitHub's free limits."""

import importlib
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_BYTES = 100 * 1000 * 1000
FREE_RUNNERS = {"ubuntu-latest"}


def tracked_files():
    output = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout
    return [ROOT / name for name in output.split("\0") if name]


@pytest.mark.parametrize("package", ["pipeline", "search", "agents", "analysis"])
def test_package_imports(package):
    importlib.import_module(package)


def test_no_file_over_100_mb():
    too_big = [
        str(path.relative_to(ROOT))
        for path in tracked_files()
        if path.is_file() and path.stat().st_size > MAX_FILE_BYTES
    ]
    assert too_big == []


def test_git_lfs_is_not_used():
    for path in tracked_files():
        if path.name == ".gitattributes":
            assert "filter=lfs" not in path.read_text()


def test_workflows_use_only_free_runners():
    workflows = [p for p in (ROOT / ".github" / "workflows").iterdir() if p.suffix in {".yml", ".yaml"}]
    assert workflows
    for workflow in workflows:
        runners = re.findall(r"^\s*runs-on:\s*(.*?)\s*$", workflow.read_text(), re.MULTILINE)
        assert runners, f"{workflow.name} has no runner"
        assert set(runners) <= FREE_RUNNERS, f"{workflow.name} uses {runners}"
