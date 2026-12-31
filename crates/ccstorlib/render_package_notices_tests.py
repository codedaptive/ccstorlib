import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_package_notices import render_package_notices


class RenderPackageNoticesTests(unittest.TestCase):
    def test_package_provenance(self):
        cases = (
            ("ccstorlib", "System", "Apache-2.0", None),
            ("ccstorlib-estate-encryption", "System", "Apache-2.0", " and dependency resolution"),
            ("ccstorlib-persistence-kit", "System", "MIT OR Apache-2.0", " and dependency resolution"),
            ("ccstorlib-sqlcipher", "System", "Apache-2.0 AND BSD-3-Clause", " with crate-local SQLCipher sources"),
            ("ccstorlib-intellectus-lib", "Core", "MIT OR Apache-2.0", ""),
            ("ccstorlib-substrate-types", "Core", "MIT OR Apache-2.0", ""),
        )
        for name, project, expression, suffix in cases:
            with self.subTest(name=name):
                sdk = {"repository": "https://example.org/source", "commit": "abc123", "tag": "v3.0.0",
                       name.removeprefix("ccstorlib-"): {"manifest": "kit/rust/Cargo.toml"}}
                files = {
                    "Cargo.toml": (f'[package]\nname = "{name}"\nlicense = "{expression}"\n\n'
                                   '[lib]\npath = "src/lib.rs"\n').encode(),
                    "LICENSE": b"License text\r\n",
                    "NOTICE": (f"generated\nFramework\nCopyright 2030 Example.\n\nMOOT {project} is distributed "
                               "under license.\n\nExample is a trademark. Generated venue.\n\nPlaceholder.").encode(),
                }
                rendered = render_package_notices(files, sdk, "Native rights\n")
                self.assertEqual(rendered["LICENSE"], b"License text\r\n")
                self.assertEqual(rendered["NOTICE"].decode(), (
                    f"{name}\nModified by ccstorlib: upstream attribution adapted for this package.\n\n"
                    f"Framework\nCopyright 2030 Example.\n\nMOOT {project} is distributed under license.\n"
                    "Example is a trademark.\n\nSee LICENSES_THIRD_PARTY.md for sources, modifications and native notices.\n"
                ))
                third_party = rendered["LICENSES_THIRD_PARTY.md"].decode()
                self.assertIn(f"`{expression}`", third_party)
                self.assertTrue(third_party.endswith("Native rights\n"))
                if suffix is None:
                    self.assertNotIn("Cargo.toml", rendered)
                    self.assertNotIn("Rust source:", third_party)
                    continue
                manifest = tomllib.loads(rendered["Cargo.toml"].decode())
                expected = f"Modified by ccstorlib from MOOT {project} v3.0.0 for namespaced packaging{suffix}."
                self.assertEqual(manifest["package"]["metadata"]["ccstorlib"]["modification"], expected)
                self.assertEqual(manifest["lib"], {"path": "src/lib.rs"})
                self.assertIn(f"Cargo.toml: {expected}", third_party)
                self.assertIn("https://example.org/source/tree/abc123/kit/rust", third_party)
                approved = render_package_notices(files, {**sdk, "tag": "v1.2.0"}, "Native rights\n")
                original = tomllib.loads(files["Cargo.toml"].decode())
                original["package"]["metadata"] = {"ccstorlib": {
                    "modification": f"Modified by ccstorlib from MOOT {project} v1.2.0 for namespaced packaging{suffix}."
                }}
                self.assertEqual(tomllib.loads(approved["Cargo.toml"].decode()), original)


if __name__ == "__main__":
    unittest.main()
