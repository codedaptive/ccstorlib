import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("git_blobs", Path(__file__).with_name("git_blobs.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class GitBlobsTests(unittest.TestCase):
    def test_revision_must_be_a_full_commit_sha(self):
        self.assertEqual(module._check_revision("a" * 40), "a" * 40)
        for revision in ("HEAD", "v1.0.0", "a" * 39, "A" * 40, "a" * 40 + "\n"):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                module._check_revision(revision)

    def test_tree_listing_is_parsed(self):
        listing = b"100644 blob 1111\ta b.rs\x00120000 blob 2222\tlink\x00"
        self.assertEqual(module._parse_tree(listing), {"a b.rs": ("100644", "1111"), "link": ("120000", "2222")})


if __name__ == "__main__":
    unittest.main()
