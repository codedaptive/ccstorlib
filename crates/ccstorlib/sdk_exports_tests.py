import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("sdk_exports", Path(__file__).with_name("sdk_exports.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

KIT = "packages/kits/PersistenceKit/rust/src"
ERROR = f"{KIT}/error/storage_error.rs"
STORAGE = f"{KIT}/storage.rs"
KEY_PATH = "packages/kits/PersistenceKit/rust/src/encryption/install_key_path_occupied.rs"


def exports(sources):
    tree = {path: ("100644", path) for path in sources}
    return module.sdk_exports(tree, lambda oids: {oid: sources[oid].encode() for oid in oids})


def found(result):
    return {entry["name"]: entry["location"] for entry in result["found"]}


class SdkExportsTests(unittest.TestCase):
    def test_declarations_are_reported_with_path_and_line(self):
        result = exports({
            ERROR: "pub enum StorageError {\n    MigrationFailed {\n        detail: String,\n    },\n}\n",
            KEY_PATH: "use x;\n\npub fn install_key_path_occupied(\n) {}\n",
        })
        self.assertEqual(found(result), {
            "StorageError::MigrationFailed": f"{ERROR}:2",
            "install_key_path_occupied": f"{KEY_PATH}:3",
        })

    def test_comments_usages_and_private_items_are_not_evidence(self):
        for source in ("// pub fn install_key_path_occupied(\n",
                       "/*\npub fn install_key_path_occupied(\n*/\n",
                       "fn install_key_path_occupied() {}\n",
                       "    install_key_path_occupied(storage);\n",
                       "pub use install_key_path_occupied::install_key_path_occupied;\n",
                       "pub fn install_key_path_occupied_for_test() {}\n"):
            with self.subTest(source=source):
                self.assertNotIn("install_key_path_occupied", found(exports({KEY_PATH: source})))

    def test_a_member_counts_only_inside_its_owner(self):
        source = ("pub enum Other {\n    BackendError,\n}\n"
                  "pub enum StorageError {\n    Elsewhere {\n        BackendError: u8,\n    },\n}\n"
                  "    MigrationFailed,\n")
        self.assertEqual(found(exports({ERROR: source})), {})

    def test_an_absent_declaration_names_the_file_searched(self):
        result = exports({})
        self.assertEqual(result["found"], [])
        self.assertIn({"name": "install_key_path_occupied", "searched": KEY_PATH}, result["missing"])

    def test_storage_migrate_is_located_only_when_the_trait_declares_it(self):
        declared = "pub trait Storage: Send + Sync {\n    fn migrate(&self);\n}\n"
        self.assertEqual(exports({STORAGE: declared})["storage_migrate"], f"{STORAGE}:2")
        absent = "pub trait Storage: Send + Sync {\n    // fn migrate(&self);\n}\n"
        self.assertIsNone(exports({STORAGE: absent})["storage_migrate"])


if __name__ == "__main__":
    unittest.main()
