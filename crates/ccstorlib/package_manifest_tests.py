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
                              "tag": "v1.2.0", "optional": True},
                "substrate-types": {"git": "https://github.com/codedaptive/moot-core", "tag": "v1.2.0"},
                "estate-encryption": {"path": "../../../libs/EstateEncryption/rust"},
                "postgres": {"version": "0.19", "features": ["with-uuid-1", "with-chrono-0_4"]},
                "rusqlite": {"workspace": True},
                "serde_json": {"workspace": True},
                "postgres-native-tls": "0.5",
                "native-tls": "0.2",
            },
            "target": {"cfg(unix)": {"dependencies": {"libc": "0.2"}}},
            "test": [{"name": "main", "path": "tests/main.rs"}],
            "dev-dependencies": {"serde_json": {"workspace": True}},
        }
        versions = {"intellectus-lib": "0.1.0", "estate-encryption": "0.1.0", "substrate-types": "1.0.0-skeleton"}
        workspace = {
            "rusqlite": {"version": "0.44", "default-features": False,
                         "features": ["cache", "sqlcipher", "limits", "modern_sqlite"]},
            "serde_json": {"version": "1", "features": ["float_roundtrip"]},
        }
        result = package_manifest(upstream, versions, workspace)
        for key in ("test", "dev-dependencies"):
            self.assertNotIn(key, result)
        self.assertNotIn("publish", result["package"])
        self.assertEqual(result["package"]["license"], "Apache-2.0")
        self.assertEqual(result["lib"], {"name": "persistence_kit", "test": False, "doctest": False})
        self.assertEqual(result["features"], {"test-support": ["estate-encryption/test-init-seam"]})
        self.assertEqual(result["target"], {"cfg(unix)": {"dependencies": {"libc": "0.2"}}})
        self.assertEqual(result["dependencies"], {
            "telemetry": {"package": "ccstorlib-intellectus-lib", "version": "=0.1.0",
                          "path": "../ccstorlib-intellectus-lib", "optional": True},
            "substrate-types": {"package": "ccstorlib-substrate-types", "version": "=1.0.0-skeleton",
                                "path": "../ccstorlib-substrate-types"},
            "estate-encryption": {"package": "ccstorlib-estate-encryption", "version": "=0.1.0",
                                  "path": "../ccstorlib-estate-encryption"},
            "postgres": {"version": "0.19", "features": ["with-uuid-1", "with-chrono-0_4"]},
            "rusqlite": {"version": "0.44", "default-features": False,
                         "features": ["cache", "sqlcipher", "limits", "modern_sqlite"]},
            "serde_json": {"version": "1", "features": ["float_roundtrip"]},
            "postgres-native-tls": "0.5",
            "native-tls": "0.2",
        })

    def test_inherited_production_sections(self):
        for section in ("dependencies", "build-dependencies"):
            with self.subTest(section=section):
                target = {section: {"engine": {"workspace": True, "features": ["trace"], "optional": True}}}
                upstream = {"package": {"name": "example"}, "target": {"cfg(unix)": target},
                            "dependencies": {"engine": {"workspace": True}}}
                workspace = {"engine": {"version": "2", "features": ["cache"]}}
                result = package_manifest(upstream, {}, workspace)
                self.assertEqual(result["target"]["cfg(unix)"][section]["engine"],
                                 {"version": "2", "features": ["cache", "trace"], "optional": True})
                self.assertEqual(result["dependencies"]["engine"], {"version": "2", "features": ["cache"]})

    def test_reject_unmatched_dependency(self):
        for spec in [{"path": "../unstaged"}, {"workspace": True},
                     {"git": "https://example.org/other", "tag": "v1.2.0"},
                     {"git": "https://github.com/codedaptive/moot-core", "tag": "v1.1.8"},
                     {"git": "https://github.com/codedaptive/moot-core", "tag": "v1.1.9"}]:
            versions = {"substrate-types": "1.0.0-skeleton"} if "git" in spec else {}
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                package_manifest({"package": {"name": "persistence-kit"},
                                  "dependencies": {"substrate-types": spec}}, versions, {})

    def test_package_terms(self):
        for name, declared, expected in [
            ("persistence-kit", "MIT OR Apache-2.0", "MIT OR Apache-2.0"),
            ("sqlcipher", "Apache-2.0", "Apache-2.0 AND BSD-3-Clause"),
        ]:
            with self.subTest(name=name):
                upstream = {"package": {"name": name, "license": declared, "repository": "https://example.org"}}
                package = package_manifest(upstream, {}, {})["package"]
                self.assertEqual(package["license"], expected)
                self.assertNotIn("repository", package)

    def test_reject_path_names(self):
        for name in ("x/../../escape", "x\\..\\escape", "C:escape", "..", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package_manifest({"package": {"name": name}}, {}, {})


if __name__ == "__main__":
    unittest.main()
