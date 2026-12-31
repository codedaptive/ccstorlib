#!/usr/bin/env python3
"""Report the migrations layout, pack gaps and required declarations of a moot-system commit. No behaviour is tested."""
import argparse
import json
import sys
import tomllib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))

from git_blobs import git_blobs
from sdk_exports import sdk_exports
from sdk_layout import _find_migrations, sdk_layout

_PINNED = "c2cbfc0faa52c90914293bc48dd5803fc3565b98"


def _dependencies(manifest, workspace):
    tables = [manifest, *manifest.get("target", {}).values()]
    declared = {name: value for table in tables for key in ("dependencies", "build-dependencies")
                for name, value in table.get(key, {}).items()}
    return {name: workspace[name] if isinstance(value, dict) and value.get("workspace") else value
            for name, value in declared.items()}


def _pack_gaps(manifests, workspace):
    pack = []
    for root, manifest in manifests.items():
        if manifest["package"].get("publish") is False:
            pack.append(f"{root}: publish = false")
        pack += [f"{root}: git dependency {name}" for name, value in _dependencies(manifest, workspace).items()
                 if isinstance(value, dict) and "git" in value]
    return pack


def _migrations(manifests, facade):
    return {"source_package": _find_migrations(manifests),
            "facade_feature": "migrations" in facade.get("features", {}),
            "installed_behaviour": "not tested"}


def _rusqlite_version(manifest, workspace):
    rusqlite = _dependencies(manifest, workspace).get("rusqlite")
    return rusqlite.get("version") if isinstance(rusqlite, dict) else rusqlite


def _rusqlite_gap(manifests, workspace):
    roots = ("packages/kits/PersistenceKit/rust", "packages/libs/EstateEncryption/rust")
    found = [{"location": f"{root}/Cargo.toml", "version": _rusqlite_version(manifests[root], workspace)}
             for root in roots]
    return {"required": "0.44", "manifests": found, "behavioral_proof": "not run"}


def _crate(root, manifest, workspace, tree, read):
    sources = [oid for path, (_, oid) in tree.items() if path.startswith(f"{root}/src/") and path.endswith(".rs")]
    blobs = read(sources)
    return {
        "path": root,
        "package": manifest["package"]["name"],
        "version": manifest["package"].get("version"),
        "rusqlite": _rusqlite_version(manifest, workspace),
        "rust_source_lines": sum(len(blobs[oid].splitlines()) for oid in sources),
    }


def _report(source, revision):
    _, tree, read = git_blobs(source, revision)
    roots, manifests, _, _ = sdk_layout(tree, read)
    oid = tree["Cargo.toml"][1]
    workspace = tomllib.loads(read([oid])[oid].decode())["workspace"]["dependencies"]
    facade = tomllib.loads(Path(__file__).resolve().with_name("Cargo.toml").read_text())
    return {
        "provenance": {"repository": "codedaptive/moot-system", "revision": revision,
                       "tag": "v1.2.0" if revision == _PINNED else None},
        "crates": [_crate(root, manifests[root], workspace, tree, read) for root in roots],
        "migrations": _migrations(manifests, facade),
        "pack_gaps": _pack_gaps(manifests, workspace),
        "api": {"evidence": "declaration lines in known definition files; re-export and compile not checked",
                **sdk_exports(tree, read)},
        "rusqlite_gap": _rusqlite_gap(manifests, workspace),
        "behaviour_tested": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="local public moot-system Git repository")
    parser.add_argument("--revision", default=_PINNED, help="full commit SHA")
    args = parser.parse_args()
    try:
        report = _report(args.source, args.revision)
    except (ValueError, OSError) as error:
        print(f"inspect_sdk: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
