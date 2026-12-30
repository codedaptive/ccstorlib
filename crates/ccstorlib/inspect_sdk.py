#!/usr/bin/env python3
"""Report the layout gaps, pack gaps and missing exports of a moot-system commit. No behaviour is tested."""
import argparse
import json
import sys
import tomllib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))

from git_blobs import git_blobs
from sdk_layout import sdk_layout

_PINNED = "b130a2b44d4d492eeb189b7f1415c9bedfbeba55"
_MISSING_EXPORTS = (
    "StorageError::FrozenSchemaRequiresMigration",
    "StorageError::StorageLayoutRequiresMigration",
    "SchemaMigrationError",
    "SchemaUpgradeAdmission",
    "mint_schema_upgrade_admission",
    "upgrade_storage_layout",
    "migrate_schema",
    "NotAPersistenceKitStore",
    "platform_default_from_home_in_folder",
    "EstateEncryptionConfig::off",
)


def _dependencies(manifest):
    tables = [manifest, *manifest.get("target", {}).values()]
    return {name: value for table in tables for key in ("dependencies", "build-dependencies")
            for name, value in table.get(key, {}).items()}


def _gaps(manifests):
    names = {manifest["package"]["name"].replace("-", "_") for manifest in manifests.values()}
    layout = [] if "persistence_kit_schema_migrations" in names else ["no persistence_kit_schema_migrations package"]
    pack = []
    for root, manifest in manifests.items():
        if manifest["package"].get("publish") is False:
            pack.append(f"{root}: publish = false")
        pack += [f"{root}: git dependency {name}" for name, value in _dependencies(manifest).items()
                 if isinstance(value, dict) and "git" in value]
    return layout, pack


def _missing_exports(revision):
    if revision != _PINNED:
        return {"evidence": "not assessed for this revision", "names": None}
    return {"evidence": "source inspection pinned to this revision", "names": list(_MISSING_EXPORTS)}


def _facade_gaps(facade):
    return [] if "migrations" in facade.get("features", {}) else ["ccstorlib has no migrations feature"]


def _storage_migrate(revision):
    if revision != _PINNED:
        return {"evidence": "not assessed for this revision", "location": None}
    return {"evidence": "Storage::migrate is still available; this is not proof of installer-only upgrade isolation "
                        "(source inspection pinned to this revision)",
            "location": "packages/kits/PersistenceKit/rust/src/storage.rs:386"}


def _rusqlite_version(manifest):
    rusqlite = _dependencies(manifest).get("rusqlite")
    return rusqlite.get("version") if isinstance(rusqlite, dict) else rusqlite


def _rusqlite_gap(manifests, revision):
    found = []
    for root, line in (("packages/kits/PersistenceKit/rust", 68), ("packages/libs/EstateEncryption/rust", 45)):
        location = f"{root}/Cargo.toml" + (f":{line}" if revision == _PINNED else "")
        found.append({"location": location, "version": _rusqlite_version(manifests[root])})
    return {"required": "0.44", "manifests": found, "behavioral_proof": "not run"}


def _crate(root, manifest, tree, read):
    sources = [oid for path, (_, oid) in tree.items() if path.startswith(f"{root}/src/") and path.endswith(".rs")]
    blobs = read(sources)
    return {
        "path": root,
        "package": manifest["package"]["name"],
        "version": manifest["package"].get("version"),
        "rusqlite": _rusqlite_version(manifest),
        "rust_source_lines": sum(len(blobs[oid].splitlines()) for oid in sources),
    }


def _report(source, revision):
    _, tree, read = git_blobs(source, revision)
    roots, manifests, _, _ = sdk_layout(tree, read)
    layout, pack = _gaps(manifests)
    facade = tomllib.loads(Path(__file__).resolve().with_name("Cargo.toml").read_text())
    return {
        "provenance": {"repository": "codedaptive/moot-system", "revision": revision,
                       "tag": "v1.1.9" if revision == _PINNED else None},
        "crates": [_crate(root, manifests[root], tree, read) for root in roots],
        "source_layout_gaps": layout,
        "facade_gaps": _facade_gaps(facade),
        "pack_gaps": pack,
        "missing_exports": _missing_exports(revision),
        "storage_migrate": _storage_migrate(revision),
        "rusqlite_gap": _rusqlite_gap(manifests, revision),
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
