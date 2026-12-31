import hashlib
import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
SPEC = importlib.util.spec_from_file_location("extract_source", Path(__file__).with_name("extract_source.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

BUILD = "packages/libs/SQLCipher/rust/build.rs"
VERSION = "packages/libs/SQLCipher/rust/src/vendored_engine_version.rs"
BUILD_IN = b'let a = manifest_dir.join("..").join("Sources").join("SQLCipher");'
BUILD_OUT = b'let a = manifest_dir.join("Sources").join("SQLCipher");'
VERSION_IN = b'let s = root.join("../Sources/SQLCipher");'
VERSION_OUT = b'let s = root.join("Sources/SQLCipher");'
DIGESTS = {"original_build_sha256": hashlib.sha256(BUILD_IN).hexdigest(),
           "original_engine_version_sha256": hashlib.sha256(VERSION_IN).hexdigest()}


class ExtractSourceTests(unittest.TestCase):
    def test_relocation_changes_only_the_source_paths(self):
        both = {BUILD: BUILD_OUT, VERSION: VERSION_OUT}
        for case, files, digests, expected in (
            ("unpinned", {BUILD: BUILD_IN, VERSION: VERSION_IN}, None, both),
            ("pinned originals", {BUILD: BUILD_IN, VERSION: VERSION_IN}, DIGESTS, both),
            ("no version source", {BUILD: BUILD_IN}, None, {BUILD: BUILD_OUT}),
        ):
            with self.subTest(case):
                module._relocate_sources(files, BUILD, digests)
                self.assertEqual(files, expected)

    def test_relocation_rejects_mismatches(self):
        for case, build, version, digests in (
            ("build path absent", b"let a = elsewhere;", VERSION_IN, None),
            ("build path twice", BUILD_IN + BUILD_IN, VERSION_IN, None),
            ("version path absent", BUILD_IN, b"let s = elsewhere;", None),
            ("version path twice", BUILD_IN, VERSION_IN + VERSION_IN, None),
            ("build digest differs", BUILD_IN + b"\n", VERSION_IN, DIGESTS),
            ("version digest differs", BUILD_IN, VERSION_IN + b"\n", DIGESTS),
            ("pinned version source absent", BUILD_IN, None, DIGESTS),
        ):
            files = {BUILD: build} if version is None else {BUILD: build, VERSION: version}
            with self.subTest(case), self.assertRaises(ValueError):
                module._relocate_sources(files, BUILD, digests)

    def test_only_the_pinned_revision_has_locked_digests(self):
        pinned = module._pinned_digests("c2cbfc0faa52c90914293bc48dd5803fc3565b98")
        self.assertEqual(pinned["original_build_sha256"],
                         "5caa6e50617e8e9836ce5defe5cf9678ecc39399cdebf9dfe726d81818dd410e")
        self.assertEqual(pinned["original_engine_version_sha256"],
                         "89ff55370d352624a740ce7d7234033b6e8f486c04417e9b05b977a654b4d417")
        self.assertIsNone(module._pinned_digests("0" * 40))

    def test_only_the_pinned_revision_checks_the_notices(self):
        with self.assertRaisesRegex(ValueError, "^upstream notice digest mismatch: LICENSE$"):
            module._pinned_digests("c2cbfc0faa52c90914293bc48dd5803fc3565b98", {"LICENSE": b"altered"})
        self.assertIsNone(module._pinned_digests("0" * 40, {"LICENSE": b"altered"}))


if __name__ == "__main__":
    unittest.main()
