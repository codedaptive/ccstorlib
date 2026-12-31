#!/usr/bin/env python3
"""Stage the ccstorlib source packages from the objects of a local moot-system Git repository."""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))

from extract_source import extract_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="local Git repository, bare or not")
    parser.add_argument("--output", required=True, type=Path, help="new or empty directory")
    parser.add_argument("--revision", default="c2cbfc0faa52c90914293bc48dd5803fc3565b98", help="full commit SHA")
    args = parser.parse_args()
    try:
        roots, count = extract_source(args.source, args.output, args.revision)
    except (ValueError, OSError) as error:
        print(f"extract: {error}", file=sys.stderr)
        return 1
    print(f"revision {args.revision}\nfiles {count}\n" + "\n".join(f"crate {root}" for root in roots))
    return 0


if __name__ == "__main__":
    sys.exit(main())
