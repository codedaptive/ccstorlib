import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_workspace import prepare_workspace


class PrepareWorkspaceTests(unittest.TestCase):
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
                    roots["kits/PersistenceKit/migrations"] = "persistence-kit-schema-migrations"
                files = {}
                for root, name in roots.items():
                    manifest = f'[package]\nname = "{name}"\nversion = "1.2.3"\n'
                    files[f"packages/{root}/Cargo.toml"] = manifest.encode()
                    files[f"packages/{root}/src/lib.rs"] = b"pub fn sample() {}"
                    files[f"packages/{root}/LICENSE"] = b"Apache-2.0"
                    files[f"packages/{root}/NOTICE"] = name.encode()
                    files[f"packages/{root}/SOURCE.md"] = b"not for distribution"
                    files[f"packages/{root}/src/nested/NOTICE"] = b"unrelated"
                    files[f"packages/{root}/src/nested/Cargo.toml"] = b'[package]\nname = "other"'
                    files[f"packages/{root}/src/nested/src/lib.rs"] = b"unrelated"
                for path in ("build.rs", "Sources/SQLCipher/sqlite3.c", "Sources/SQLCipher/include/sqlite3.h",
                             "Sources/SQLCipher/include/module.modulemap", "Sources/SQLCipher/LICENSE.md"):
                    files[f"packages/libs/SQLCipher/rust/{path}"] = b"original\r\n"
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
                native = "crates/ccstorlib-sqlcipher/Sources/SQLCipher/"
                for path in ("sqlite3.c", "include/sqlite3.h", "include/module.modulemap", "LICENSE.md"):
                    self.assertEqual(result[native + path], b"original\r\n")
                self.assertIn(b"original\r\n", result["crates/ccstorlib-sqlcipher/LICENSES_THIRD_PARTY.md"])


if __name__ == "__main__":
    unittest.main()
