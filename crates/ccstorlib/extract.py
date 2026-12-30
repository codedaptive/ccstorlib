#!/usr/bin/env python3
"""Stage the ccstorlib source packages from the objects of a local moot-system Git repository."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

DEFAULT_REVISION = "b130a2b44d4d492eeb189b7f1415c9bedfbeba55"
KIT = "packages/kits/PersistenceKit"
SQLCIPHER = "packages/libs/SQLCipher/rust"
CRATES = (f"{KIT}/rust", "packages/libs/EstateEncryption/rust", SQLCIPHER)
NATIVE = "packages/libs/SQLCipher/Sources/SQLCipher"
NOTICES = ("LICENSE", "NOTICE", "docs/LICENSES_THIRD_PARTY.md")
MIGRATIONS = "persistence_kit_schema_migrations"
BUILD_OLD = b'manifest_dir.join("..").join("Sources").join("SQLCipher")'
BUILD_NEW = b'manifest_dir.join("Sources").join("SQLCipher")'


class ExtractError(Exception):
    pass


def check_revision(revision):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
        raise ExtractError("revision must be a full lowercase commit SHA")
    return revision


def check_entry(path, mode):
    parts = path.split("/")
    if any(part in ("", ".", "..") or part.casefold() == ".git" for part in parts) or re.search(r"[\\:\x00-\x1f]", path):
        raise ExtractError(f"unsafe path: {path!r}")
    if mode not in ("100644", "100755"):
        raise ExtractError(f"not a regular file (mode {mode}): {path}")


def parse_tree(data):
    tree = {}
    for record in filter(None, data.split(b"\0")):
        meta, path = record.split(b"\t", 1)
        mode, _, oid = meta.decode("ascii").split()
        tree[path.decode("utf-8", "surrogateescape")] = (mode, oid)
    return tree


def find_migrations(manifests):
    found = [root for root, manifest in manifests.items()
             if manifest.get("package", {}).get("name", "").replace("-", "_") == MIGRATIONS]
    if len(found) > 1:
        raise ExtractError(f"more than one {MIGRATIONS} package: {found}")
    return found[0] if found else None


def native_files(paths):
    staged = {}
    for path in paths:
        name = path.removeprefix(f"{NATIVE}/")
        if name != path and (name in ("sqlite3.c", "LICENSE.md") or name.startswith("include/")):
            staged[f"{SQLCIPHER}/Sources/SQLCipher/{name}"] = path
    return staged


def select_files(paths, manifests):
    """Map each staged path to its repository path; `manifests` holds one parsed Cargo.toml per crate root."""
    staged = {notice: notice for notice in NOTICES}
    required = list(NOTICES)
    for root, manifest in manifests.items():
        folders = ["src"] + (["examples"] if "example" in manifest else [])
        prefixes = tuple(f"{root}/{folder}/" for folder in folders)
        wanted = (f"{root}/Cargo.toml", f"{root}/build.rs")
        staged.update({path: path for path in paths if path in wanted or path.startswith(prefixes)})
        staged.update({f"{root}/{Path(notice).name}": notice for notice in NOTICES})
        required += [f"{root}/Cargo.toml", f"{root}/src/lib.rs"]
        if "example" in manifest and not any(path.startswith(prefixes[-1]) for path in paths):
            raise ExtractError(f"declared examples are missing: {root}")
    staged.update(native_files(paths))
    native = ("sqlite3.c", "LICENSE.md", "include/sqlite3.h")
    required += [f"{SQLCIPHER}/build.rs", *(f"{SQLCIPHER}/Sources/SQLCipher/{name}" for name in native)]
    missing = [path for path in required if path not in staged or staged[path] not in paths]
    if missing:
        raise ExtractError(f"required files are missing: {', '.join(missing)}")
    if len({path.casefold() for path in staged}) != len(staged):
        raise ExtractError("staged paths differ only by letter case")
    return staged


def relocate_build_script(script):
    if script.count(BUILD_OLD) != 1:
        raise ExtractError("SQLCipher build.rs does not have the one expected source path")
    return script.replace(BUILD_OLD, BUILD_NEW)


def git(repository, *args, stdin=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    result = subprocess.run(["git", "-C", str(repository), *args], stdin=stdin, capture_output=True, env=env)
    if result.returncode:
        raise ExtractError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def read_blobs(repository, oids):
    with tempfile.TemporaryFile() as request:
        request.write("".join(f"{oid}\n" for oid in oids).encode())
        request.seek(0)
        stream = git(repository, "cat-file", "--batch", stdin=request)
    blobs, offset = {}, 0
    for oid in oids:
        end = stream.index(b"\n", offset)
        header = stream[offset:end].split()
        if len(header) != 3 or header[1] != b"blob":
            raise ExtractError(f"object is not available locally: {oid}")
        offset = end + 1 + int(header[2])
        blobs[oid] = stream[end + 1:offset]
        offset += 1
    return blobs


def within(path, base):
    return base.exists() and any(part.exists() and os.path.samefile(part, base) for part in (path, *path.parents))


def check_output(source, output):
    def ask(*args):
        return git(source, "rev-parse", *args).decode().strip()

    roots = [ask("--absolute-git-dir")]
    if ask("--is-bare-repository") == "false":
        roots.append(ask("--show-toplevel"))
    if not any(os.path.samefile(source, root) for root in roots):
        raise ExtractError("source must be the root of a Git repository")
    roots.append(ask("--path-format=absolute", "--git-common-dir"))
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ExtractError("output must be a new or empty directory")
    target = output.resolve()
    if any(within(target, Path(root)) or within(Path(root), target) for root in roots):
        raise ExtractError("output overlaps the source repository")
    return target


def extract(source, output, revision):
    check_revision(revision)
    target = check_output(source, output)
    if git(source, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip() != revision:
        raise ExtractError("revision is not a commit SHA")
    tree = parse_tree(git(source, "ls-tree", "-r", "-z", "--full-tree", revision))
    candidates = [path for path in tree if path.startswith(f"{KIT}/") and path.endswith("/Cargo.toml")]
    candidates += [f"{root}/Cargo.toml" for root in CRATES]
    absent = [path for path in candidates if path not in tree]
    if absent:
        raise ExtractError(f"required files are missing: {', '.join(absent)}")
    for path in candidates:
        check_entry(path, tree[path][0])
    texts = read_blobs(source, [tree[path][1] for path in candidates])
    parsed = {path.removesuffix("/Cargo.toml"): tomllib.loads(texts[tree[path][1]].decode()) for path in candidates}
    migrations = find_migrations(parsed)
    roots = [*CRATES, *([migrations] if migrations and migrations not in CRATES else [])]
    staged = select_files(tree, {root: parsed[root] for root in roots})
    for path in staged.values():
        check_entry(path, tree[path][0])
    blobs = read_blobs(source, [tree[path][1] for path in staged.values()])
    files = {name: blobs[tree[path][1]] for name, path in staged.items()}
    files[f"{SQLCIPHER}/build.rs"] = relocate_build_script(files[f"{SQLCIPHER}/build.rs"])
    for name, data in files.items():
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "xb") as handle:
            handle.write(data)
    return roots, len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="local Git repository, bare or not")
    parser.add_argument("--output", required=True, type=Path, help="new or empty directory")
    parser.add_argument("--revision", default=DEFAULT_REVISION, help="full commit SHA")
    args = parser.parse_args()
    try:
        roots, count = extract(args.source, args.output, args.revision)
    except (ExtractError, OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        print(f"extract: {error}", file=sys.stderr)
        return 1
    print(f"revision {args.revision}\nfiles {count}\n" + "\n".join(f"crate {root}" for root in roots))
    return 0


if __name__ == "__main__":
    sys.exit(main())
