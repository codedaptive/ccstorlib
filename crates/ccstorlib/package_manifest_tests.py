import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_manifest import package_manifest


class PackageManifestTests(unittest.TestCase):
    def test_package_manifest(self):
        upstream = {
            "package": {"name": "persistence-kit", "version": "0.1.0", "publish": False},
            "features": {"test-support": ["estate-encryption/test-init-seam"]},
            "dependencies": {
                "telemetry": {"package": "intellectus-lib", "git": "https://github.com/codedaptive/moot-core",
                              "tag": "v1.1.9", "optional": True},
                "estate-encryption": {"path": "../../../libs/EstateEncryption/rust"},
                "postgres": {"version": "0.19", "features": ["with-uuid-1", "with-chrono-0_4"]},
                "rusqlite": {"version": "0.31", "features": ["sqlcipher", "limits", "modern_sqlite"]},
            },
            "target": {"cfg(unix)": {"dependencies": {"libc": "0.2"}}},
            "test": [{"name": "main", "path": "tests/main.rs"}],
            "dev-dependencies": {"serde_json": {"workspace": True}},
        }
        result = package_manifest(upstream, {"intellectus-lib": "0.3.1", "estate-encryption": "0.1.0"})
        for key in ("test", "dev-dependencies"):
            self.assertNotIn(key, result)
        self.assertNotIn("publish", result["package"])
        self.assertEqual(result["package"]["license"], "Apache-2.0")
        self.assertEqual(result["lib"], {"name": "persistence_kit", "test": False, "doctest": False})
        self.assertEqual(result["features"], {"test-support": ["estate-encryption/test-init-seam"]})
        self.assertEqual(result["target"], {"cfg(unix)": {"dependencies": {"libc": "0.2"}}})
        self.assertEqual(result["dependencies"], {
            "telemetry": {"package": "ccstorlib-intellectus-lib", "version": "=0.3.1",
                          "path": "../ccstorlib-intellectus-lib", "optional": True},
            "estate-encryption": {"package": "ccstorlib-estate-encryption", "version": "=0.1.0",
                                  "path": "../ccstorlib-estate-encryption"},
            "postgres": {"version": "0.19", "features": ["with-uuid-1", "with-chrono-0_4"]},
            "rusqlite": {"version": "0.31", "features": ["sqlcipher", "limits", "modern_sqlite"]},
        })

    def test_reject_unmatched_dependency(self):
        for spec in [{"path": "../unstaged"}, {"git": "https://example.org/other", "tag": "v1.1.9"},
                     {"git": "https://github.com/codedaptive/moot-core", "tag": "v1.1.8"}]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                package_manifest({"package": {"name": "persistence-kit"},
                                  "dependencies": {"substrate-types": spec}}, {})

    def test_package_terms(self):
        for name, declared, expected in [
            ("persistence-kit", "MIT OR Apache-2.0", "MIT OR Apache-2.0"),
            ("sqlcipher", "Apache-2.0", "Apache-2.0 AND BSD-3-Clause"),
        ]:
            with self.subTest(name=name):
                upstream = {"package": {"name": name, "license": declared, "repository": "https://example.org"}}
                package = package_manifest(upstream, {})["package"]
                self.assertEqual(package["license"], expected)
                self.assertNotIn("repository", package)

    def test_reject_path_names(self):
        for name in ("x/../../escape", "x\\..\\escape", "C:escape", "..", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package_manifest({"package": {"name": name}}, {})


if __name__ == "__main__":
    unittest.main()
