"""Tests for scripts/checks/verify_tarball_readme.py."""

import io
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "checks" / "verify_tarball_readme.py"
README_PATH = "x/README.txt"


def run_check(tarball: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(tarball), "x"],
        capture_output=True,
        text=True,
    )


def make_tarball(tarball: Path, entries: list[tuple[str, bytes]]) -> None:
    with tarfile.open(tarball, "w:gz") as archive:
        for name, content in entries:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))


def test_t6_one_nonempty_readme_passes(tmp_path: Path):
    tarball = tmp_path / "release.tar.gz"
    make_tarball(tarball, [(README_PATH, b"Instructions")])

    result = run_check(tarball)

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("entries", "reason"),
    [
        ([], "found 0"),
        ([(README_PATH, b"")], "empty"),
        ([("README.txt", b"Instructions")], "found 0"),
        ([(README_PATH, b"First"), (README_PATH, b"Second")], "found 2"),
    ],
    ids=["missing", "empty", "outside-prefix", "duplicate"],
)
def test_t7_invalid_readme_fails(tmp_path: Path, entries, reason):
    tarball = tmp_path / "release.tar.gz"
    make_tarball(tarball, entries)

    result = run_check(tarball)

    assert result.returncode != 0
    assert README_PATH in result.stderr
    assert reason in result.stderr


def test_nonregular_readme_fails(tmp_path: Path):
    tarball = tmp_path / "release.tar.gz"
    with tarfile.open(tarball, "w:gz") as archive:
        member = tarfile.TarInfo(README_PATH)
        member.type = tarfile.SYMTYPE
        member.linkname = "other.txt"
        archive.addfile(member)

    result = run_check(tarball)

    assert result.returncode != 0
    assert README_PATH in result.stderr
    assert "regular file" in result.stderr


def test_t8_git_archive_includes_generated_readme(tmp_path: Path):
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is required to test git archive --add-file")

    subprocess.run([git, "init", "--quiet"], cwd=tmp_path, check=True)
    tree = subprocess.run(
        [git, "mktree"], cwd=tmp_path, input="", capture_output=True, text=True, check=True
    ).stdout.strip()
    (tmp_path / "README.txt").write_text("Instructions\n", encoding="utf-8")

    tarball = tmp_path / "release.tar.gz"
    subprocess.run(
        [git, "archive", "--format=tar.gz", "--prefix=x/", "--add-file=README.txt",
         "-o", str(tarball), tree],
        cwd=tmp_path,
        check=True,
    )
    result = run_check(tarball)

    assert result.returncode == 0, result.stderr
