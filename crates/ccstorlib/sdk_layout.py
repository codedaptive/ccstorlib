"""Select the files of the public SDK that make up the ccstorlib source packages."""
import re
import tomllib
from pathlib import Path

_KIT = "packages/kits/PersistenceKit"
_SQLCIPHER = "packages/libs/SQLCipher/rust"
_CRATES = (f"{_KIT}/rust", "packages/libs/EstateEncryption/rust", _SQLCIPHER)
_NATIVE = "packages/libs/SQLCipher/Sources/SQLCipher"
_NOTICES = ("LICENSE", "NOTICE", "docs/LICENSES_THIRD_PARTY.md")
_MIGRATIONS = "persistence_kit_schema_migrations"


def _check_entry(path, mode):
    parts = path.split("/")
    if any(part in ("", ".", "..") or part.casefold() == ".git" for part in parts) or re.search(r"[\\:\x00-\x1f]", path):
        raise ValueError(f"unsafe path: {path!r}")
    if mode not in ("100644", "100755"):
        raise ValueError(f"not a regular file (mode {mode}): {path}")


def _find_migrations(manifests):
    found = [root for root, manifest in manifests.items()
             if manifest.get("package", {}).get("name", "").replace("-", "_") == _MIGRATIONS]
    if len(found) > 1:
        raise ValueError(f"more than one {_MIGRATIONS} package: {found}")
    return found[0] if found else None


def _native_files(paths):
    staged = {}
    for path in paths:
        name = path.removeprefix(f"{_NATIVE}/")
        if name != path and (name in ("sqlite3.c", "LICENSE.md") or name.startswith("include/")):
            staged[f"{_SQLCIPHER}/Sources/SQLCipher/{name}"] = path
    return staged


def _select_files(paths, manifests):
    staged = {path: path for path in (*_NOTICES, "Cargo.toml")}
    required = [*_NOTICES, "Cargo.toml"]
    for root, manifest in manifests.items():
        folders = ["src"] + (["examples"] if "example" in manifest else [])
        prefixes = tuple(f"{root}/{folder}/" for folder in folders)
        wanted = (f"{root}/Cargo.toml", f"{root}/build.rs")
        staged.update({path: path for path in paths if path in wanted or path.startswith(prefixes)})
        staged.update({f"{root}/{Path(notice).name}": notice for notice in _NOTICES})
        required += [f"{root}/Cargo.toml", f"{root}/src/lib.rs"]
        if "example" in manifest and not any(path.startswith(prefixes[-1]) for path in paths):
            raise ValueError(f"declared examples are missing: {root}")
    staged.update(_native_files(paths))
    native = ("sqlite3.c", "LICENSE.md", "include/sqlite3.h")
    required += [f"{_SQLCIPHER}/build.rs", *(f"{_SQLCIPHER}/Sources/SQLCipher/{name}" for name in native)]
    missing = [path for path in required if path not in staged or staged[path] not in paths]
    if missing:
        raise ValueError(f"required files are missing: {', '.join(missing)}")
    if len({path.casefold() for path in staged}) != len(staged):
        raise ValueError("staged paths differ only by letter case")
    return staged


def sdk_layout(tree, read):
    """Return the crate roots, their parsed manifests, the staged-to-source path map and the SQLCipher build script."""
    candidates = [path for path in tree if path.startswith(f"{_KIT}/") and path.endswith("/Cargo.toml")]
    candidates += [f"{root}/Cargo.toml" for root in _CRATES]
    absent = [path for path in candidates if path not in tree]
    if absent:
        raise ValueError(f"required files are missing: {', '.join(absent)}")
    for path in candidates:
        _check_entry(path, tree[path][0])
    texts = read([tree[path][1] for path in candidates])
    parsed = {path.removesuffix("/Cargo.toml"): tomllib.loads(texts[tree[path][1]].decode()) for path in candidates}
    migrations = _find_migrations(parsed)
    roots = [*_CRATES, *([migrations] if migrations and migrations not in _CRATES else [])]
    manifests = {root: parsed[root] for root in roots}
    staged = _select_files(tree, manifests)
    for path in staged.values():
        _check_entry(path, tree[path][0])
    return roots, manifests, staged, f"{_SQLCIPHER}/build.rs"
