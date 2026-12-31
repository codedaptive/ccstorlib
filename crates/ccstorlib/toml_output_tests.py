import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from toml_output import toml_output


class TomlOutputTests(unittest.TestCase):
    def test_cargo_tables_round_trip(self):
        for tables in [
            {"workspace": {"members": ["crates/*"], "resolver": "2"}},
            {"package": {"description": 'Unicode 𝄞\n"quoted"\\\x7f', "autotests": False}},
            {"target": {'cfg(target_os = "linux")': {"dependencies": {"libc": "0.2"}}}},
            {"dependencies": {"a.b": {"features": ["x", "y"], "optional": True, "version": "=0.1.0"}}},
            {"dependencies": {
                "rusqlite": {"version": "0.44", "default-features": False,
                             "features": ["cache", "sqlcipher", "limits", "modern_sqlite"]},
                "serde_json": {"version": "1", "features": ["float_roundtrip"]},
                "substrate-types": {"version": "=1.0.0-skeleton", "package": "ccstorlib-substrate-types"},
            }},
            {"example": [{"name": "digest", "test": True}], "features": {"default": []}},
        ]:
            with self.subTest(tables=tables):
                self.assertEqual(tomllib.loads(toml_output(tables)), tables)


if __name__ == "__main__":
    unittest.main()
