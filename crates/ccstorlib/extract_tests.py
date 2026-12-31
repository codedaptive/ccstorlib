import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest import mock

SPEC = importlib.util.spec_from_file_location("extract", Path(__file__).with_name("extract.py"))
extract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extract)


class ExtractTests(unittest.TestCase):
    def test_a_short_revision_exits_1_with_the_reason(self):
        argv = ["extract.py", "--source", "s", "--output", "o", "--revision", "HEAD"]
        errors = io.StringIO()
        with mock.patch("sys.argv", argv), contextlib.redirect_stderr(errors):
            self.assertEqual(extract.main(), 1)
        self.assertEqual(errors.getvalue(), "extract: revision must be a full lowercase commit SHA\n")


if __name__ == "__main__":
    unittest.main()
