import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from toml_output import toml_output
from verify_packaged_notices import verify_packaged_notices

PACKAGES = ("ccstorlib", "ccstorlib-estate-encryption", "ccstorlib-intellectus-lib", "ccstorlib-persistence-kit",
            "ccstorlib-sqlcipher", "ccstorlib-substrate-types")
NATIVE = ("build.rs", "src/vendored_engine_version.rs", "Sources/SQLCipher/LICENSE.md", "Sources/SQLCipher/sqlite3.c",
          "Sources/SQLCipher/include/module.modulemap", "Sources/SQLCipher/include/sqlite3.h")
ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
LOCK = Path("/pins/public-sdk.lock.toml")


class VerifyPackagedNoticesTests(unittest.TestCase):
    def setUp(self):
        self.packages = {name: Path("/unpacked", name) for name in PACKAGES}
        self.facade_lock = self.packages["ccstorlib"] / LOCK.name
        names = ("LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md")
        self.notices = {name: dict.fromkeys(names, ABC_SHA256) for name in PACKAGES}
        self.files = {directory / name: b"abc" for directory in self.packages.values() for name in names}
        self.files.update({self.packages["ccstorlib-sqlcipher"] / path: b"abc" for path in NATIVE})
        self.enterContext(patch.object(Path, "resolve", lambda path: path))
        self.enterContext(patch.object(Path, "is_file", lambda path: path in self.files))
        self.enterContext(patch.object(Path, "read_bytes", lambda path: self.files[path]))
        self.enterContext(patch.object(Path, "stat", lambda path: SimpleNamespace(st_size=len(self.files[path]))))
        self._pin()

    def _pin(self, size=3):
        sdk = {"license": "LICENSE", "notices": ["NOTICE", "docs/LICENSES_THIRD_PARTY.md"]}
        sql = {"amalgamation_bytes": size, "packaged_sha256": dict.fromkeys(NATIVE, ABC_SHA256)}
        pins = {"moot-system": dict(sdk, sqlcipher=sql), "moot-core": sdk, "packaged_notice_sha256": self.notices}
        self.files[LOCK] = self.files[self.facade_lock] = toml_output(pins).encode()

    def test_every_packaged_digest_and_lock_byte(self):
        self.assertEqual(verify_packaged_notices(self.packages, LOCK), (18, 6))
        for path in self.files.keys() - {LOCK}:
            altered = self.files[path][:-1] + b"!"
            with self.subTest(path=path), patch.dict(self.files, {path: altered}):
                with self.assertRaises(ValueError):
                    verify_packaged_notices(self.packages, LOCK)

    def test_package_and_notice_inventories(self):
        with self.assertRaisesRegex(ValueError, "packaged notice inventory differs"):
            verify_packaged_notices({**self.packages, "unexpected": Path("/other")}, LOCK)
        for name in ("ccstorlib", "ccstorlib-intellectus-lib"):
            with self.subTest(name=name), patch.dict(self.notices[name], {}, clear=True):
                self._pin()
                with self.assertRaisesRegex(ValueError, f"incomplete packaged notice inventory for {name}$"):
                    verify_packaged_notices(self.packages, LOCK)

    def test_non_local_input_with_matching_bytes(self):
        linked = self.packages["ccstorlib-sqlcipher"] / "Sources/SQLCipher/include/sqlite3.h"
        with patch.object(Path, "resolve", lambda path: Path("/outside") if path == linked else path):
            with self.assertRaisesRegex(ValueError, "non-local"):
                verify_packaged_notices(self.packages, LOCK)

    def test_amalgamation_size_with_matching_digest(self):
        self._pin(size=4)
        with self.assertRaisesRegex(ValueError, "wrong packaged SQLCipher amalgamation size: 3$"):
            verify_packaged_notices(self.packages, LOCK)


if __name__ == "__main__":
    unittest.main()
