"""Tests for scripts/release/build_readme_txt.py."""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "release" / "build_readme_txt.py"
TEMPLATE = REPO_ROOT / "installer" / "README.txt.template"
PRE_CHANGE_TEMPLATE = REPO_ROOT / "tests" / "fixtures" / "build_readme_txt" / "README.txt.template"
REPO_URL = "https://github.com/JDE-Projects/ExampleTool"


def run_script(app_root: Path, output_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(TEMPLATE),
            str(app_root),
            "Example Tool",
            "v1.2.3",
            REPO_URL,
            str(output_path),
        ],
        capture_output=True,
        text=True,
    )


def make_app(tmp_path: Path, usage: str | None = None, privacy: str | None = None) -> Path:
    installer = tmp_path / "app" / "installer"
    installer.mkdir(parents=True)
    if usage is not None:
        (installer / "usage.txt").write_text(usage, encoding="utf-8")
    if privacy is not None:
        (installer / "privacy.txt").write_text(privacy, encoding="utf-8")
    return installer.parent


def test_default_matches_previous_output(tmp_path: Path):
    app_root = make_app(tmp_path, usage="Use it carefully.\n")
    output = tmp_path / "README.txt"

    result = run_script(app_root, output)

    expected = (
        PRE_CHANGE_TEMPLATE.read_text(encoding="utf-8")
        .replace("{{APP_NAME}}", "Example Tool")
        .replace("{{VERSION}}", "v1.2.3")
        .replace("{{REPO_URL}}", REPO_URL)
        .replace("{{ISSUES_URL}}", f"{REPO_URL}/issues")
        .replace("{{USAGE}}", "Use it carefully.")
        + "\n"
    )
    assert result.returncode == 0, result.stderr
    assert output.read_text(encoding="utf-8") == expected


def test_app_privacy_replaces_default(tmp_path: Path):
    app_root = make_app(tmp_path, privacy="No network access.\nNo data collection.\n")
    output = tmp_path / "README.txt"

    result = run_script(app_root, output)

    text = output.read_text(encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert "Privacy\n  No network access.\n  No data collection.\n  Privacy policy:" in text
    assert "Other than the job you ask of it" not in text


def test_missing_usage_leaves_usage_empty(tmp_path: Path):
    app_root = make_app(tmp_path)
    output = tmp_path / "README.txt"

    result = run_script(app_root, output)

    assert result.returncode == 0, result.stderr
    assert "{{USAGE}}" not in output.read_text(encoding="utf-8")


def test_no_placeholders_left(tmp_path: Path):
    app_root = make_app(tmp_path, usage="Instructions", privacy="No telemetry.")
    output = tmp_path / "README.txt"

    result = run_script(app_root, output)

    assert result.returncode == 0, result.stderr
    assert "{{" not in output.read_text(encoding="utf-8")


def test_output_is_utf8(tmp_path: Path):
    app_root = make_app(tmp_path, usage="Wait… then continue.")
    output = tmp_path / "README.txt"

    result = run_script(app_root, output)

    assert result.returncode == 0, result.stderr
    assert "Wait… then continue." in output.read_text(encoding="utf-8")
