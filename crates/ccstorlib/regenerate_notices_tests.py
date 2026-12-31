import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regenerate_notices import _inputs, regenerate_notices


class RegenerateNoticesTests(unittest.TestCase):
    def test_inputs_reject_each_altered_native_file(self):
        staged, prepared = Path("staged"), Path("prepared")
        directories = [prepared / "crates" / f"ccstorlib-{name}" for name in (
            "sqlcipher", "intellectus-lib", "substrate-types", "estate-encryption",
            "persistence-kit",
        )]
        root = prepared / "crates/ccstorlib-sqlcipher"
        native = {"Sources/SQLCipher/sqlite3.c": b"abc", "Sources/SQLCipher/LICENSE.md": b"hello"}
        pins = {"moot-system": {"sqlcipher": {"packaged_sha256": {
            "Sources/SQLCipher/sqlite3.c": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            "Sources/SQLCipher/LICENSE.md": "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
        }}}}
        for changed in native:
            files = {root / name: data for name, data in native.items()}
            files[root / changed] += b"!"
            with self.subTest(changed=changed), patch.object(Path, "iterdir", return_value=directories), \
                    patch.object(Path, "read_bytes", lambda path: files.get(path, b"package input")):
                with self.assertRaises(ValueError) as failure:
                    _inputs(staged, prepared, pins)
                self.assertEqual(str(failure.exception), f"SQLCipher digest mismatch: {changed}")

    def test_regenerate_notices(self):
        names = ("ccstorlib", "ccstorlib-estate-encryption", "ccstorlib-intellectus-lib",
                 "ccstorlib-persistence-kit",
                 "ccstorlib-sqlcipher", "ccstorlib-substrate-types")
        pins = {"moot-system": {"repository": "system", "commit": "a", "tag": "v1.2.0"},
                "moot-core": {"repository": "core", "commit": "b", "tag": "v1.2.0"}}
        packages = {}
        for name in names:
            project = "Core" if name in ("ccstorlib-intellectus-lib", "ccstorlib-substrate-types") else "System"
            pins[f"moot-{project.lower()}"][name.removeprefix("ccstorlib-")] = {"manifest": "rust/Cargo.toml"}
            packages[name] = {
                "Cargo.toml": f'[package]\nname = "{name}"\nlicense = "Apache-2.0"\n\n[lib]\n'.encode(),
                "LICENSE": b"Apache text",
                "NOTICE": f"generated\nTitle\n\nMOOT {project} is distributed under terms.\n\nMark. Info\n\nMore".encode(),
            }
        native = packages["ccstorlib-sqlcipher"]
        native["build.rs"] = b"fn main() {}\r\n"
        native["src/vendored_engine_version.rs"] = b"use std::path::Path;\n"
        native["Sources/SQLCipher/LICENSE.md"] = b"Copyright (c) 2025, ZETETIC LLC\nRights.\n\n    * Terms.\n"
        block = b"** Copyright (c) 2011, ZETETIC LLC\n** Rights.\n**\n**     * Terms.\n**\n*/\n"
        source = (b'#define SQLITE_VERSION "3.7.8"\n#define CIPHER_VERSION_NUMBER 4.5.6\n'
                  + block + block.replace(b"2011", b"2009") + block)
        native["Sources/SQLCipher/sqlite3.c"] = source
        result = regenerate_notices(pins, packages)
        expected = {f"crates/{name}/{file}" for name in names for file in ("LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md")}
        expected.update(f"crates/{name}/Cargo.toml" for name in names[1:])
        expected.update({"crates/ccstorlib-sqlcipher/build.rs", "crates/ccstorlib-sqlcipher/src/vendored_engine_version.rs"})
        self.assertEqual(set(result), expected)
        self.assertEqual(result["crates/ccstorlib-sqlcipher/build.rs"],
                         b"// Modified by ccstorlib from MOOT System v1.2.0: build SQLCipher from the crate-local Sources directory.\n"
                         b"fn main() {}\r\n")
        self.assertEqual(result["crates/ccstorlib-sqlcipher/src/vendored_engine_version.rs"],
                         b"// Modified by ccstorlib from MOOT System v1.2.0: read engine versions from the crate-local Sources directory.\n"
                         b"use std::path::Path;\n")
        for name in names:
            with self.subTest(name=name):
                notice = result[f"crates/{name}/LICENSES_THIRD_PARTY.md"]
                self.assertIn(b"SQLCipher 4.5.6 (SQLite 3.7.8)", notice)
                self.assertEqual(notice.split(b"```text\n")[1], (
                    b"Copyright (c) 2011, ZETETIC LLC\nCopyright (c) 2009, ZETETIC LLC\n\n"
                    b"Copyright (c) 2025, ZETETIC LLC\nRights.\n\n    * Terms.\n```\n"
                ))
        native["Sources/SQLCipher/sqlite3.c"] = source + block.replace(b"Terms.", b"Other terms.")
        with self.assertRaisesRegex(ValueError, "BSD"):
            regenerate_notices(pins, packages)


if __name__ == "__main__":
    unittest.main()
