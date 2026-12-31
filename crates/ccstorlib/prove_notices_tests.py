import os
import shutil
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB))
import extract_source
from git_blobs import git_blobs
from prepare_workspace import _verify_core_notices
from verify_packaged_notices import verify_packaged_notices

LOCK = LIB / "public-sdk.lock.toml"
PINS = tomllib.loads(LOCK.read_text())


def _changed_original(repository, revision, path="NOTICE"):
    roots, tree, read = git_blobs(repository, revision)
    original = tree[path][1]

    def changed_read(oids):
        blobs = read(oids)
        if original in blobs:
            blobs[original] += b"\n"
        return blobs

    return roots, tree, changed_read


class RegeneratedNotices(unittest.TestCase):
    def test_deterministic_tracked_outputs(self):
        crates = {Path("crates", name) for name in PINS["packaged_notice_sha256"]}
        expected = {crate / name for crate in crates for name in ("LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md")}
        expected.update(crate / "Cargo.toml" for crate in crates if crate.name != "ccstorlib")
        expected.update({Path("crates/ccstorlib-sqlcipher/build.rs"),
                         Path("crates/ccstorlib-sqlcipher/src/vendored_engine_version.rs")})
        self.assertEqual(len(expected), 29)
        with TemporaryDirectory() as scratch:
            first, second = Path(scratch) / "first", Path(scratch) / "second"
            for output in (first, second):
                subprocess.run([sys.executable, "-I", "-B", LIB / "regenerate_notices.py",
                                "--system", os.environ["NOTICE_SYSTEM"], "--core", os.environ["NOTICE_CORE"],
                                "--output", output], check=True)
                files = set()
                for path in output.rglob("*"):
                    self.assertFalse(path.is_symlink(), path)
                    if not path.is_dir():
                        files.add(path.relative_to(output))
                self.assertEqual(files, expected)
            for path in sorted(expected):
                data = (first / path).read_bytes()
                self.assertEqual(data, (second / path).read_bytes(), path)
                self.assertEqual(data, (LIB.parents[1] / path).read_bytes(), path)
        print(f"PASS: two regenerations match each other and all {len(expected)} tracked files byte for byte")

    def test_system_extractor_rejects_changed_notice_before_writing(self):
        system = Path(os.environ["NOTICE_SYSTEM"]).resolve(strict=True)
        revision = PINS["moot-system"]["commit"]
        with TemporaryDirectory() as scratch, patch.object(extract_source, "git_blobs", side_effect=_changed_original):
            output = Path(scratch) / "staged"
            with self.assertRaises(ValueError) as failure:
                extract_source.extract_source(system, output, revision)
            self.assertEqual(str(failure.exception), "upstream notice digest mismatch: NOTICE")
            self.assertFalse(output.exists())
        print(f"PASS: moot-system {revision} rejected before writing: {failure.exception}")

    def test_core_rejects_changed_third_party_notice(self):
        core = Path(os.environ["NOTICE_CORE"]).resolve(strict=True)
        revision = PINS["moot-core"]["commit"]
        _, tree, read = _changed_original(core, revision, "docs/LICENSES_THIRD_PARTY.md")
        with self.assertRaises(ValueError) as failure:
            _verify_core_notices(tree, read)
        self.assertEqual(str(failure.exception), "upstream notice digest mismatch: docs/LICENSES_THIRD_PARTY.md")
        print(f"PASS: moot-core {revision} rejected: {failure.exception}")


class PackagedNotices(unittest.TestCase):
    def test_unpacked_archives_and_changed_copy(self):
        unpacked = Path(os.environ["CCSTORLIB_UNPACKED_SET"]).resolve(strict=True)
        packages = {path.name: path for path in unpacked.iterdir()}
        self.assertEqual(len(packages), 6)
        notices, sources = verify_packaged_notices(packages, LOCK)
        self.assertEqual((notices, sources), (18, 6))
        sql = PINS["moot-system"]["sqlcipher"]
        print(f"PASS: {len(packages)} unpacked crates, {notices} notices, {sources} SQLCipher inputs, "
              f"sqlite3.c {sql['amalgamation_bytes']} bytes")
        for path, digest in sql["packaged_sha256"].items():
            print(f"SQLCipher SHA-256 {path}: {digest}")
        with TemporaryDirectory() as scratch:
            copy = shutil.copytree(packages["ccstorlib"], Path(scratch).resolve() / "ccstorlib")
            notice = copy / "NOTICE"
            notice.write_bytes(notice.read_bytes() + b"\n")
            with self.assertRaises(ValueError) as failure:
                verify_packaged_notices({**packages, "ccstorlib": copy}, LOCK)
            self.assertEqual(str(failure.exception), f"missing, non-local or modified packaged input: {notice}")
            print(f"PASS: disposable copy rejected: {failure.exception}")


if __name__ == "__main__":
    unittest.main()
