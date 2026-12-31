import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("inspect_sdk", Path(__file__).with_name("inspect_sdk.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class InspectSdkTests(unittest.TestCase):
    def test_pack_gaps_include_inherited_git_dependencies(self):
        manifests = {"kit": {"package": {"name": "kit", "publish": False},
                             "dependencies": {"types": {"git": "u"}, "core": {"workspace": True}, "serde": "1"}}}
        self.assertEqual(module._pack_gaps(manifests, {"core": {"git": "u"}}), [
            "kit: publish = false", "kit: git dependency types", "kit: git dependency core",
        ])

    def test_migrations_package_feature_and_behaviour_are_reported_apart(self):
        package = {"upgrade": {"package": {"name": "persistence-kit-schema-migrations"}}}
        for manifests, facade, root, feature in (
                (package, {"features": {"default": []}}, "upgrade", False),
                ({}, {"features": {"migrations": []}}, None, True)):
            with self.subTest(root=root):
                self.assertEqual(module._migrations(manifests, facade), {
                    "source_package": root, "facade_feature": feature, "installed_behaviour": "not tested",
                })

    def test_rusqlite_version_is_read_from_the_member_or_the_workspace(self):
        kit, encryption = "packages/kits/PersistenceKit/rust", "packages/libs/EstateEncryption/rust"
        manifests = {kit: {"dependencies": {"rusqlite": {"workspace": True}}},
                     encryption: {"dependencies": {"rusqlite": "0.31"}}}
        self.assertEqual(module._rusqlite_gap(manifests, {"rusqlite": {"version": "0.44"}}), {
            "required": "0.44",
            "manifests": [{"location": f"{kit}/Cargo.toml", "version": "0.44"},
                          {"location": f"{encryption}/Cargo.toml", "version": "0.31"}],
            "behavioral_proof": "not run",
        })


if __name__ == "__main__":
    unittest.main()
