"""Build the README.txt included with each release download."""

import argparse
from pathlib import Path


def read_utf8(path: Path) -> str:
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()


def indent_nonblank_lines(text: str, line_ending: str) -> str:
    lines = text.strip().replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return line_ending.join(
        f"  {line}" if line.strip() else line for line in lines
    )


def build_readme(
    template_path: Path,
    app_root: Path,
    app_name: str,
    version: str,
    repo_url: str,
) -> str:
    usage_path = app_root / "installer" / "usage.txt"
    privacy_path = app_root / "installer" / "privacy.txt"
    default_privacy_path = template_path.parent / "privacy-default.txt"

    template = read_utf8(template_path)
    line_ending = "\r\n" if "\r\n" in template else "\n"
    usage = read_utf8(usage_path).strip() if usage_path.exists() else ""
    privacy = read_utf8(privacy_path) if privacy_path.exists() else read_utf8(default_privacy_path)

    return (
        template
        .replace("{{APP_NAME}}", app_name)
        .replace("{{VERSION}}", version)
        .replace("{{REPO_URL}}", repo_url)
        .replace("{{ISSUES_URL}}", f"{repo_url}/issues")
        .replace("{{USAGE}}", usage)
        .replace("{{PRIVACY}}", indent_nonblank_lines(privacy, line_ending))
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("template_path", type=Path)
    parser.add_argument("app_root", type=Path)
    parser.add_argument("app_name")
    parser.add_argument("version")
    parser.add_argument("repo_url")
    parser.add_argument("output_path", type=Path)
    args = parser.parse_args()

    readme = build_readme(
        args.template_path,
        args.app_root,
        args.app_name,
        args.version,
        args.repo_url,
    )
    line_ending = "\r\n" if "\r\n" in readme else "\n"
    with args.output_path.open("w", encoding="utf-8", newline="") as output:
        output.write(readme)
        output.write(line_ending)


if __name__ == "__main__":
    main()
