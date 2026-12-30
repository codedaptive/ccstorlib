import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("extract", Path(__file__).with_name("extract.py"))
extract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extract)

KIT = "packages/kits/PersistenceKit/rust"
ENCRYPTION = "packages/libs/EstateEncryption/rust"
CIPHER = "packages/libs/SQLCipher/rust"
NATIVE = "packages/libs/SQLCipher/Sources/SQLCipher"
TREE = [
    "LICENSE", "NOTICE", "docs/LICENSES_THIRD_PARTY.md", "README.md",
    f"{KIT}/Cargo.toml", f"{KIT}/src/lib.rs", f"{KIT}/tests/a.rs",
    f"{ENCRYPTION}/Cargo.toml", f"{ENCRYPTION}/src/lib.rs", f"{ENCRYPTION}/examples/digest.rs",
    f"{CIPHER}/Cargo.toml", f"{CIPHER}/build.rs", f"{CIPHER}/src/lib.rs",
    f"{NATIVE}/sqlite3.c", f"{NATIVE}/include/sqlite3.h", f"{NATIVE}/LICENSE.md", f"{NATIVE}/PrivacyInfo.xcprivacy",
]
MANIFESTS = {KIT: {}, ENCRYPTION: {"example": [{"name": "digest"}]}, CIPHER: {}}


class ExtractTests(unittest.TestCase):
    def test_revision_must_be_a_full_commit_sha(self):
        self.assertEqual(extract.check_revision("a" * 40), "a" * 40)
        for revision in ("HEAD", "v1.0.0", "a" * 39, "A" * 40, "a" * 40 + "\n"):
            with self.subTest(revision=revision), self.assertRaises(extract.ExtractError):
                extract.check_revision(revision)

    def test_unsafe_entries_are_rejected(self):
        extract.check_entry("src/lib.rs", "100644")
        unsafe = [("/etc/x", "100644"), ("a/../b", "100644"), ("a//b", "100644"), ("a/.GIT/config", "100644"),
                  ("a\\b", "100644"), ("src/link", "120000"), ("vendor/module", "160000")]
        for path, mode in unsafe:
            with self.subTest(path=path), self.assertRaises(extract.ExtractError):
                extract.check_entry(path, mode)

    def test_tree_listing_is_parsed(self):
        listing = b"100644 blob 1111\ta b.rs\x00120000 blob 2222\tlink\x00"
        self.assertEqual(extract.parse_tree(listing), {"a b.rs": ("100644", "1111"), "link": ("120000", "2222")})

    def test_migrations_package_is_found_by_its_name_only(self):
        named = {"x": {"package": {"name": "persistence-kit-schema-migrations"}}}
        self.assertEqual(extract.find_migrations(named), "x")
        self.assertIsNone(extract.find_migrations({"migrations": {"package": {"name": "other"}}}))
        with self.assertRaises(extract.ExtractError):
            extract.find_migrations({**named, "y": {"package": {"name": "persistence_kit_schema_migrations"}}})

    def test_selection_stages_sources_notices_and_native_files(self):
        staged = extract.select_files(TREE, MANIFESTS)
        self.assertEqual(staged[f"{CIPHER}/Sources/SQLCipher/sqlite3.c"], f"{NATIVE}/sqlite3.c")
        self.assertEqual(staged[f"{KIT}/NOTICE"], "NOTICE")
        self.assertIn(f"{ENCRYPTION}/examples/digest.rs", staged)
        for left_out in ("README.md", f"{KIT}/tests/a.rs", f"{CIPHER}/Sources/SQLCipher/PrivacyInfo.xcprivacy"):
            self.assertNotIn(left_out, staged)

    def test_selection_fails_without_a_required_file(self):
        for absent in ("NOTICE", f"{KIT}/src/lib.rs", f"{NATIVE}/sqlite3.c", f"{ENCRYPTION}/examples/digest.rs"):
            with self.subTest(absent=absent), self.assertRaises(extract.ExtractError):
                extract.select_files([path for path in TREE if path != absent], MANIFESTS)

    def test_selection_rejects_paths_that_differ_only_by_case(self):
        with self.assertRaises(extract.ExtractError):
            extract.select_files([*TREE, f"{KIT}/src/LIB.rs"], MANIFESTS)

    def test_build_script_points_inside_the_crate(self):
        script = b'let a = manifest_dir.join("..").join("Sources").join("SQLCipher");'
        self.assertEqual(extract.relocate_build_script(script), b'let a = manifest_dir.join("Sources").join("SQLCipher");')
        for changed in (b"let a = elsewhere;", script + script):
            with self.subTest(script=changed), self.assertRaises(extract.ExtractError):
                extract.relocate_build_script(changed)


if __name__ == "__main__":
    unittest.main()
