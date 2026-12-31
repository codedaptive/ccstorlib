import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_upstream_notices import verify_upstream_notices

ORIGINALS = {"LICENSE": b"abc", "NOTICE": b"",
             "docs/LICENSES_THIRD_PARTY.md": b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"}
SDK = {"license": "LICENSE", "notices": ["NOTICE", "docs/LICENSES_THIRD_PARTY.md"],
       "sha256": {"LICENSE": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
                  "NOTICE": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                  "docs/LICENSES_THIRD_PARTY.md": "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"}}


class VerifyUpstreamNoticesTests(unittest.TestCase):
    def test_every_original_must_be_present_and_exact(self):
        self.assertIsNone(verify_upstream_notices(SDK, ORIGINALS))
        for path in ORIGINALS:
            for case, originals in (
                ("changed", {**ORIGINALS, path: ORIGINALS[path] + b"\n"}),
                ("missing", {name: data for name, data in ORIGINALS.items() if name != path}),
            ):
                with self.subTest(path=path, case=case):
                    with self.assertRaises(ValueError) as caught:
                        verify_upstream_notices(SDK, originals)
                    self.assertEqual(str(caught.exception), f"upstream notice digest mismatch: {path}")


if __name__ == "__main__":
    unittest.main()
