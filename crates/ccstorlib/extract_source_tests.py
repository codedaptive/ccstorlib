import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
SPEC = importlib.util.spec_from_file_location("extract_source", Path(__file__).with_name("extract_source.py"))
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class ExtractSourceTests(unittest.TestCase):
    def test_build_script_points_inside_the_crate(self):
        script = b'let a = manifest_dir.join("..").join("Sources").join("SQLCipher");'
        self.assertEqual(module._relocate_build_script(script),
                         b'let a = manifest_dir.join("Sources").join("SQLCipher");')
        for changed in (b"let a = elsewhere;", script + script):
            with self.subTest(script=changed), self.assertRaises(ValueError):
                module._relocate_build_script(changed)


if __name__ == "__main__":
    unittest.main()
