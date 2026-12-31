import sys
import tomllib
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_workspace import _verify_core_notices, prepare_workspace

CORE_NOTICES = {"LICENSE": b"abc", "NOTICE": b"",
                "docs/LICENSES_THIRD_PARTY.md": b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"}
CORE_LOCK = """[moot-core]
license = "LICENSE"
notices = ["NOTICE", "docs/LICENSES_THIRD_PARTY.md"]

[moot-core.sha256]
LICENSE = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
NOTICE = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
"docs/LICENSES_THIRD_PARTY.md" = "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
"""


def verify_core(notices):
    tree = {path: ("100644", path) for path in notices}
    with mock.patch.object(Path, "read_text", return_value=CORE_LOCK):
        _verify_core_notices(tree, lambda oids: {oid: notices[oid] for oid in oids})


class PrepareWorkspaceTests(unittest.TestCase):
    def test_each_absent_or_altered_core_notice_is_named(self):
        verify_core(CORE_NOTICES)
        for path in CORE_NOTICES:
            for case, notices in (
                ("altered", {**CORE_NOTICES, path: b"altered"}),
                ("absent", {name: data for name, data in CORE_NOTICES.items() if name != path}),
            ):
                with self.subTest(path=path, case=case):
                    with self.assertRaises(ValueError) as caught:
                        verify_core(notices)
                    self.assertEqual(str(caught.exception), f"upstream notice digest mismatch: {path}")

    def test_support_workspace(self):
        for migrations in (False, True):
            with self.subTest(migrations=migrations):
                roots = {
                    "kits/PersistenceKit/rust": "persistence-kit",
                    "libs/EstateEncryption/rust": "estate-encryption",
                    "libs/SQLCipher/rust": "sqlcipher",
                    "libs/SubstrateTypes/rust": "substrate-types",
                    "libs/IntellectusLib/rust": "intellectus-lib",
                }
                if migrations:
                    roots["kits/PersistenceKit/rust/schema-migrations"] = "persistence-kit-schema-migrations"
                files = {"Cargo.toml": b'[workspace.dependencies]\nserde_json = {version="1", features=["float_roundtrip"]}\n'}
                core = {"intellectus-lib", "substrate-types"}
                for root, name in roots.items():
                    manifest = f'[package]\nname = "{name}"\nversion = "1.2.3"\n'
                    if name == "persistence-kit":
                        manifest += '[dependencies]\nserde_json.workspace = true\n'
                    if name == "persistence-kit-schema-migrations":
                        manifest += '[dependencies]\npersistence-kit = {path=".."}\npostgres = "0.19"\n'
                    files[f"packages/{root}/Cargo.toml"] = manifest.encode()
                    files[f"packages/{root}/src/lib.rs"] = b"pub fn sample() {}"
                    files[f"packages/{root}/LICENSE"] = b"Apache-2.0"
                    files[f"packages/{root}/NOTICE"] = name.encode()
                    notice = b"core rights\r\n" if name in core else b"system rights\r\n"
                    files[f"packages/{root}/LICENSES_THIRD_PARTY.md"] = notice
                    files[f"packages/{root}/SOURCE.md"] = b"not for distribution"
                    files[f"packages/{root}/src/nested/NOTICE"] = b"unrelated"
                    files[f"packages/{root}/src/nested/Cargo.toml"] = b'[package]\nname = "other"'
                    files[f"packages/{root}/src/nested/src/lib.rs"] = b"unrelated"
                for path in ("build.rs", "Sources/SQLCipher/sqlite3.c", "Sources/SQLCipher/include/sqlite3.h",
                             "Sources/SQLCipher/include/module.modulemap", "Sources/SQLCipher/LICENSE.md"):
                    files[f"packages/libs/SQLCipher/rust/{path}"] = b"original\r\n"
                roots.pop("kits/PersistenceKit/rust/schema-migrations", None)
                result = prepare_workspace(files)
                workspace = tomllib.loads(result["Cargo.toml"].decode())["workspace"]
                self.assertEqual(workspace["members"], ["crates/*"])
                self.assertEqual({p.split("/")[1] for p in result if p.startswith("crates/")},
                                 {f"ccstorlib-{name}" for name in roots.values()})
                for name in roots.values():
                    prefix = f"crates/ccstorlib-{name}/"
                    self.assertEqual(result[prefix + "src/lib.rs"], b"pub fn sample() {}")
                    self.assertEqual(result[prefix + "LICENSE"], b"Apache-2.0")
                    self.assertEqual(result[prefix + "NOTICE"], name.encode())
                    self.assertNotIn(prefix + "SOURCE.md", result)
                    self.assertFalse(any(path.startswith(prefix + "src/nested/") for path in result))
                    manifest = tomllib.loads(result[prefix + "Cargo.toml"].decode())
                    self.assertEqual(manifest["package"]["version"], "1.2.3")
                    self.assertEqual(manifest["package"]["name"], "ccstorlib-" + name)
                    self.assertNotIn("migrations", manifest.get("features", {}))
                    for path in ("LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md"):
                        self.assertIn(path, manifest["package"]["include"])
                    self.assertEqual(result[prefix + "LICENSES_THIRD_PARTY.md"],
                                     b"core rights\r\n" if name in core else b"system rights\r\n")
                    if name == "persistence-kit":
                        self.assertEqual(manifest["dependencies"]["serde_json"],
                                         {"version": "1", "features": ["float_roundtrip"]})
                native = "crates/ccstorlib-sqlcipher/Sources/SQLCipher/"
                for path in ("sqlite3.c", "include/sqlite3.h", "include/module.modulemap", "LICENSE.md"):
                    self.assertEqual(result[native + path], b"original\r\n")
                self.assertNotIn(b"original\r\n", result["crates/ccstorlib-sqlcipher/LICENSES_THIRD_PARTY.md"])
                self.assertEqual(result["crates/ccstorlib-sqlcipher/build.rs"], b"original\r\n")


if __name__ == "__main__":
    unittest.main()
