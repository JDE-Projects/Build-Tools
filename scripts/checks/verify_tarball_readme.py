"""Check that a release tarball contains exactly one non-empty README.txt at its root."""

import argparse
import sys
import tarfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tarball", type=Path)
    parser.add_argument("prefix_folder", metavar="prefix-folder")
    args = parser.parse_args()

    path = f"{args.prefix_folder.rstrip('/')}/README.txt"
    try:
        with tarfile.open(args.tarball, "r:*") as archive:
            matches = [member for member in archive if member.name == path]
    except (OSError, EOFError, tarfile.TarError) as exc:
        print(f"verify_tarball_readme: could not read {args.tarball}: {exc}", file=sys.stderr)
        return 1

    if len(matches) != 1:
        print(
            f"verify_tarball_readme: expected exactly one {path}, found {len(matches)}",
            file=sys.stderr,
        )
        return 1
    if not matches[0].isfile():
        print(f"verify_tarball_readme: {path} is not a regular file", file=sys.stderr)
        return 1
    if matches[0].size <= 0:
        print(f"verify_tarball_readme: {path} is empty", file=sys.stderr)
        return 1

    print(f"verify_tarball_readme: found one non-empty regular file at {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
