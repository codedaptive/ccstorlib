import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("inspect_sdk", Path(__file__).with_name("inspect_sdk.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class InspectSdkTests(unittest.TestCase):
    def test_layout_and_pack_gaps_are_reported_apart(self):
        manifests = {"kit": {"package": {"name": "kit", "publish": False},
                             "dependencies": {"types": {"git": "u"}, "serde": "1"}}}
        self.assertEqual(module._gaps(manifests), (
            ["no persistence_kit_schema_migrations package"],
            ["kit: publish = false", "kit: git dependency types"],
        ))

    def test_missing_exports_are_claimed_for_the_pinned_revision_only(self):
        pinned = module._missing_exports("b130a2b44d4d492eeb189b7f1415c9bedfbeba55")
        self.assertIn("mint_schema_upgrade_admission", pinned["names"])
        self.assertIsNone(module._missing_exports("a" * 40)["names"])

    def test_facade_migrations_feature_gap_is_its_own_entry(self):
        for facade, gaps in (({"features": {"default": []}}, ["ccstorlib has no migrations feature"]),
                             ({"features": {"migrations": []}}, [])):
            with self.subTest(facade=facade):
                self.assertEqual(module._facade_gaps(facade), gaps)

    def test_storage_migrate_is_located_for_the_pinned_revision_only(self):
        pinned = module._storage_migrate("b130a2b44d4d492eeb189b7f1415c9bedfbeba55")
        self.assertEqual(pinned["location"], "packages/kits/PersistenceKit/rust/src/storage.rs:386")
        self.assertIn("not proof", pinned["evidence"])
        self.assertIsNone(module._storage_migrate("a" * 40)["location"])

    def test_rusqlite_gap_cites_lines_for_the_pinned_revision_only(self):
        manifests = {root: {"dependencies": {"rusqlite": {"version": "0.31"}}} for root in
                     ("packages/kits/PersistenceKit/rust", "packages/libs/EstateEncryption/rust")}
        for revision, persistence, encryption in (
                ("b130a2b44d4d492eeb189b7f1415c9bedfbeba55", ":68", ":45"),
                ("a" * 40, "", "")):
            with self.subTest(revision=revision):
                self.assertEqual(module._rusqlite_gap(manifests, revision), {
                    "required": "0.44",
                    "manifests": [
                        {"location": f"packages/kits/PersistenceKit/rust/Cargo.toml{persistence}", "version": "0.31"},
                        {"location": f"packages/libs/EstateEncryption/rust/Cargo.toml{encryption}", "version": "0.31"},
                    ],
                    "behavioral_proof": "not run",
                })


if __name__ == "__main__":
    unittest.main()
