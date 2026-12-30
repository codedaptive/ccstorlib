#!/usr/bin/env python3
"""Prepare ccstorlib support packages from staged moot-system and pinned public moot-core objects."""
import argparse
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_source import _check_output
from git_blobs import git_blobs
from package_manifest import package_manifest
from toml_output import toml_output

_CORE_REVISION = "2fbefc04fe270c41b33640dea40355afe4a20ed1"
_CORE = {"packages/libs/SubstrateTypes/rust": "substrate-types",
         "packages/libs/IntellectusLib/rust": "intellectus-lib"}
_SYSTEM = {"packages/kits/PersistenceKit/rust": "persistence-kit",
           "packages/libs/EstateEncryption/rust": "estate-encryption",
           "packages/libs/SQLCipher/rust": "sqlcipher"}
_MIGRATIONS = "persistence_kit_schema_migrations"
_NATIVE = ("Sources/SQLCipher/sqlite3.c", "Sources/SQLCipher/include/sqlite3.h",
           "Sources/SQLCipher/include/module.modulemap", "Sources/SQLCipher/LICENSE.md")


def _core_files(tree, read):
    files = {}
    for root in _CORE:
        paths = [f"{root}/Cargo.toml", *(p for p in tree if p.startswith(f"{root}/src/") and p.endswith(".rs"))]
        paths += ["LICENSE", "NOTICE"]
        blobs = read([tree[path][1] for path in paths])
        for path in paths:
            mode, oid = tree[path]
            if mode not in ("100644", "100755"):
                raise ValueError(f"not a regular file: {path}")
            files[f"{root}/{path.removeprefix(root + '/')}"] = blobs[oid]
    return files


def _staged_files(staged):
    files = {}
    prefixes = ("packages/kits/PersistenceKit/", *(root + "/" for root in _SYSTEM))
    for path in staged.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"staged symlink: {path}")
        relative = path.relative_to(staged).as_posix()
        if not relative.startswith(prefixes) or not path.is_file():
            continue
        if path.suffix == ".rs" or path.name in ("Cargo.toml", "LICENSE", "NOTICE") or relative.endswith(_NATIVE):
            files[relative] = path.read_bytes()
    return files


def _manifests(files):
    manifests = {}
    for root, expected in {**_SYSTEM, **_CORE}.items():
        manifest = tomllib.loads(files[f"{root}/Cargo.toml"].decode())
        if manifest["package"]["name"] != expected:
            raise ValueError(f"expected {expected} in {root}")
        manifests[root] = manifest
    migrations = {}
    for path, data in files.items():
        if not path.startswith("packages/kits/PersistenceKit/") or not path.endswith("/Cargo.toml"):
            continue
        if "src" in path.split("/") or "examples" in path.split("/"):
            continue
        manifest = tomllib.loads(data.decode())
        name = manifest.get("package", {}).get("name", "")
        if name.replace("-", "_") == _MIGRATIONS:
            migrations[path.removesuffix("/Cargo.toml")] = manifest
    if len(migrations) > 1:
        raise ValueError(f"duplicate {_MIGRATIONS}")
    return manifests | migrations


def _rust_source(path, root, files):
    relative = path.removeprefix(root + "/")
    if not relative.endswith(".rs") or "\\" in relative or ":" in relative:
        return False
    if any(not part or part.startswith(".") for part in relative.split("/")):
        return False
    return not any(f"{root}/{parent.as_posix()}/Cargo.toml" in files for parent in Path(relative).parents)


def _package_files(root, manifest, files):
    required = ["src/lib.rs", "LICENSE", "NOTICE"]
    native = manifest["package"]["name"] == "sqlcipher"
    if native:
        required.extend(["build.rs", *_NATIVE])
    selected = {name: files[f"{root}/{name}"] for name in required}
    prefixes = [f"{root}/src/"]
    if "example" in manifest:
        prefixes.append(f"{root}/examples/")
    for path, data in files.items():
        if path == f"{root}/build.rs" or (path.startswith(tuple(prefixes)) and _rust_source(path, root, files)):
            selected[path.removeprefix(root + "/")] = data
    if native:
        selected["LICENSES_THIRD_PARTY.md"] = (b"Native SQLCipher sources (BSD-3-Clause)\n\n"
                                               + selected["Sources/SQLCipher/LICENSE.md"])
    return selected


def prepare_workspace(files):
    manifests = _manifests(files)
    versions = {m["package"]["name"]: m["package"]["version"] for m in manifests.values()}
    workspace = {"workspace": {"resolver": "2", "members": ["crates/*"]}}
    output = {"Cargo.toml": toml_output(workspace).encode()}
    for root, upstream in manifests.items():
        manifest = package_manifest(upstream, versions)
        package = _package_files(root, upstream, files)
        package["Cargo.toml"] = toml_output(manifest).encode()
        prefix = f"crates/{manifest['package']['name']}"
        output.update({f"{prefix}/{path}": data for path, data in package.items()})
    return output


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", required=True)
    parser.add_argument("--core", required=True, help="local public moot-core Git repository")
    parser.add_argument("--output", required=True, help="new or empty directory")
    args = parser.parse_args()
    try:
        if not all((args.staged, args.core, args.output)):
            raise ValueError("directory arguments must not be empty")
        staged, core = Path(args.staged).resolve(strict=True), Path(args.core).resolve(strict=True)
        if not any(staged.iterdir()) or not any(core.iterdir()):
            raise ValueError("staged and core directories must not be empty")
        roots, tree, read = git_blobs(core, _CORE_REVISION)
        output = _check_output([staged, core, *roots], Path(args.output))
        files = prepare_workspace(_staged_files(staged) | _core_files(tree, read))
        for path, data in files.items():
            destination = output / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(data)
            if path.endswith("/Cargo.toml"):
                package = tomllib.loads(data.decode())["package"]
                print(package["name"], package["version"])
        if "crates/ccstorlib-persistence-kit-schema-migrations/Cargo.toml" not in files:
            print(f"installer gap: no {_MIGRATIONS} package", file=sys.stderr)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    _main()
