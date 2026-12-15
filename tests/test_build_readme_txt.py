"""Tests for scripts/release/build_readme_txt.py."""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "release" / "build_readme_txt.py"
TEMPLATE = REPO_ROOT / "installer" / "README.txt.template"
SERVER_TEMPLATE = REPO_ROOT / "installer" / "README-server.txt.template"
PRE_CHANGE_TEMPLATE = REPO_ROOT / "tests" / "fixtures" / "build_readme_txt" / "README.txt.template"
REPO_URL = "https://github.com/JDE-Projects/ExampleTool"


def run_script(
    app_root: Path,
    output_path: Path,
    *,
    template: Path = TEMPLATE,
    require_app_text: bool = False,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(template),
            str(app_root),
            "Example Tool",
            "v1.2.3",
            REPO_URL,
            str(output_path),
            *(["--require-app-text"] if require_app_text else []),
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


def test_t1_strict_matches_default_with_app_text(tmp_path: Path):
    app_root = make_app(tmp_path, usage="Instructions", privacy="No telemetry.")
    default_output = tmp_path / "default.txt"
    strict_output = tmp_path / "strict.txt"

    default = run_script(app_root, default_output)
    strict = run_script(app_root, strict_output, require_app_text=True)

    assert default.returncode == 0, default.stderr
    assert strict.returncode == 0, strict.stderr
    assert strict_output.read_bytes() == default_output.read_bytes()


@pytest.mark.parametrize(
    ("usage", "privacy", "filename"),
    [
        pytest.param(None, "No telemetry.", "usage.txt", id="T2-missing-usage"),
        pytest.param("Instructions", None, "privacy.txt", id="T3-missing-privacy"),
        pytest.param(" \t\n", "No telemetry.", "usage.txt", id="T4-blank-usage"),
        pytest.param("Instructions", " \t\n", "privacy.txt", id="blank-privacy"),
    ],
)
def test_strict_requires_nonblank_app_text(tmp_path: Path, usage, privacy, filename):
    app_root = make_app(tmp_path, usage=usage, privacy=privacy)
    output = tmp_path / "README.txt"

    result = run_script(app_root, output, require_app_text=True)

    assert result.returncode != 0
    assert filename in result.stderr
    assert not output.exists()


def test_t5_server_template_links_to_tagged_licenses(tmp_path: Path):
    app_root = make_app(tmp_path, usage="Instructions", privacy="No telemetry.")
    output = tmp_path / "README.txt"

    result = run_script(app_root, output, template=SERVER_TEMPLATE, require_app_text=True)

    assert result.returncode == 0, result.stderr
    readme = output.read_text(encoding="utf-8")
    license_section = readme.split("\nLicense\n", 1)[1]
    assert f"{REPO_URL}/blob/v1.2.3/LICENSE" in license_section
    assert f"{REPO_URL}/blob/v1.2.3/THIRD-PARTY-LICENSES.txt" in license_section
    assert "This tool bundles third-party code" in license_section
    assert "in this folder" not in readme
    assert "{{" not in readme
