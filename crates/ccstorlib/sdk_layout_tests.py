import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("sdk_layout", Path(__file__).with_name("sdk_layout.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

KIT = "packages/kits/PersistenceKit/rust"
ENCRYPTION = "packages/libs/EstateEncryption/rust"
CIPHER = "packages/libs/SQLCipher/rust"
NATIVE = "packages/libs/SQLCipher/Sources/SQLCipher"
TREE = [
    "LICENSE", "NOTICE", "docs/LICENSES_THIRD_PARTY.md", "README.md", "Cargo.toml",
    f"{KIT}/Cargo.toml", f"{KIT}/src/lib.rs", f"{KIT}/tests/a.rs",
    f"{ENCRYPTION}/Cargo.toml", f"{ENCRYPTION}/src/lib.rs", f"{ENCRYPTION}/examples/digest.rs",
    f"{CIPHER}/Cargo.toml", f"{CIPHER}/build.rs", f"{CIPHER}/src/lib.rs",
    f"{NATIVE}/sqlite3.c", f"{NATIVE}/include/sqlite3.h", f"{NATIVE}/LICENSE.md", f"{NATIVE}/PrivacyInfo.xcprivacy",
]
MANIFESTS = {KIT: {}, ENCRYPTION: {"example": [{"name": "digest"}]}, CIPHER: {}}


class SdkLayoutTests(unittest.TestCase):
    def test_unsafe_entries_are_rejected(self):
        module._check_entry("src/lib.rs", "100644")
        unsafe = [("/etc/x", "100644"), ("a/../b", "100644"), ("a//b", "100644"), ("a/.GIT/config", "100644"),
                  ("a\\b", "100644"), ("src/link", "120000"), ("vendor/module", "160000")]
        for path, mode in unsafe:
            with self.subTest(path=path), self.assertRaises(ValueError):
                module._check_entry(path, mode)

    def test_migrations_package_is_found_by_its_name_only(self):
        named = {"x": {"package": {"name": "persistence-kit-schema-migrations"}}}
        self.assertEqual(module._find_migrations(named), "x")
        self.assertIsNone(module._find_migrations({"migrations": {"package": {"name": "other"}}}))
        with self.assertRaises(ValueError):
            module._find_migrations({**named, "y": {"package": {"name": "persistence_kit_schema_migrations"}}})

    def test_selection_stages_sources_notices_and_native_files(self):
        staged = module._select_files(TREE, MANIFESTS)
        self.assertEqual(staged[f"{CIPHER}/Sources/SQLCipher/sqlite3.c"], f"{NATIVE}/sqlite3.c")
        self.assertEqual(staged[f"{KIT}/NOTICE"], "NOTICE")
        self.assertEqual(staged["Cargo.toml"], "Cargo.toml")
        self.assertEqual(staged[f"{KIT}/Cargo.toml"], f"{KIT}/Cargo.toml")
        self.assertIn(f"{ENCRYPTION}/examples/digest.rs", staged)
        for left_out in ("README.md", f"{KIT}/tests/a.rs", f"{CIPHER}/Sources/SQLCipher/PrivacyInfo.xcprivacy"):
            self.assertNotIn(left_out, staged)

    def test_selection_fails_without_a_required_file(self):
        for absent in ("NOTICE", "Cargo.toml", f"{KIT}/src/lib.rs", f"{NATIVE}/sqlite3.c", f"{ENCRYPTION}/examples/digest.rs"):
            with self.subTest(absent=absent), self.assertRaises(ValueError):
                module._select_files([path for path in TREE if path != absent], MANIFESTS)

    def test_selection_rejects_paths_that_differ_only_by_case(self):
        with self.assertRaises(ValueError):
            module._select_files([*TREE, f"{KIT}/src/LIB.rs"], MANIFESTS)


if __name__ == "__main__":
    unittest.main()
