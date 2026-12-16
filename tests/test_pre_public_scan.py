"""Tests for pre-public-scan.sh check 4 (local-only files), run as a subprocess.

Each test builds a throwaway git repo. A stand-in gitleaks that always reports
clean is put first on PATH, commits use a GitHub no-reply address, and the repo
carries an MIT LICENSE, so checks 1, 3 and 5 pass and the exit code reflects
check 4 alone.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "pre-public-scan.sh"

BASH = shutil.which("bash")
GIT = shutil.which("git")
pytestmark = pytest.mark.skipif(
    BASH is None or GIT is None, reason="bash or git not found on PATH"
)

NOREPLY = "test@users.noreply.github.com"
HISTORY_HEADER = "still in history"
CURRENT_HEADER = "remove from the repo (and history)"


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        [GIT, "-C", str(repo), *args], check=True, capture_output=True, text=True
    )


def commit_all(repo: Path, message: str) -> None:
    # -f: a global ignore list may hide names like status.md, which are the
    # very files these tests need committed.
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.email", NOREPLY)
    git(r, "config", "user.name", "Test")
    git(r, "config", "commit.gpgsign", "false")
    (r / "LICENSE").write_text("MIT License\n")
    (r / "README.md").write_text("readme\n")
    commit_all(r, "initial")
    return r


def run_scan(repo: Path, tmp_path: Path) -> subprocess.CompletedProcess:
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(exist_ok=True)
    fake = fake_bin / "gitleaks"
    fake.write_text("#!/usr/bin/env bash\nexit 0\n", newline="\n")
    fake.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")
    return subprocess.run(
        [BASH, str(SCRIPT), str(repo)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def section_after(output: str, header: str) -> list[str]:
    """Return the indented path lines listed under the line containing header."""
    lines = output.splitlines()
    for i, line in enumerate(lines):
        if header in line:
            found = []
            for item in lines[i + 1 :]:
                if not item.startswith("    "):
                    break
                found.append(item.strip())
            return found
    return []


def test_clean_repo_passes(repo: Path, tmp_path: Path):
    result = run_scan(repo, tmp_path)
    assert result.returncode == 0, result.stdout
    assert HISTORY_HEADER not in result.stdout
    assert CURRENT_HEADER not in result.stdout


def test_deleted_claude_md_and_status_md_flagged_from_history(
    repo: Path, tmp_path: Path
):
    (repo / "CLAUDE.md").write_text("agent notes\n")
    (repo / "status.md").write_text("status\n")
    commit_all(repo, "add local files")
    (repo / "CLAUDE.md").unlink()
    (repo / "status.md").unlink()
    commit_all(repo, "remove local files")

    result = run_scan(repo, tmp_path)

    assert result.returncode == 1, result.stdout
    assert sorted(section_after(result.stdout, HISTORY_HEADER)) == [
        "CLAUDE.md",
        "status.md",
    ]
    assert CURRENT_HEADER not in result.stdout


def test_current_file_reported_separately_from_history(repo: Path, tmp_path: Path):
    (repo / "roadmap.md").write_text("plans\n")
    (repo / "CLAUDE.md").write_text("agent notes\n")
    commit_all(repo, "add files")
    (repo / "CLAUDE.md").unlink()
    commit_all(repo, "remove CLAUDE.md")

    result = run_scan(repo, tmp_path)

    assert result.returncode == 1, result.stdout
    assert section_after(result.stdout, CURRENT_HEADER) == ["roadmap.md"]
    assert section_after(result.stdout, HISTORY_HEADER) == ["CLAUDE.md"]


def test_file_only_on_other_branch_is_flagged(repo: Path, tmp_path: Path):
    git(repo, "switch", "-q", "-c", "side")
    (repo / ".env").write_text("X=1\n")
    commit_all(repo, "add env on side branch")
    git(repo, "switch", "-q", "main")

    result = run_scan(repo, tmp_path)

    assert result.returncode == 1, result.stdout
    assert section_after(result.stdout, HISTORY_HEADER) == [".env"]


def test_deleted_safe_file_is_not_flagged(repo: Path, tmp_path: Path):
    (repo / "app.py").write_text("print('hi')\n")
    commit_all(repo, "add app")
    (repo / "app.py").unlink()
    commit_all(repo, "remove app")

    result = run_scan(repo, tmp_path)

    assert result.returncode == 0, result.stdout
    assert HISTORY_HEADER not in result.stdout
