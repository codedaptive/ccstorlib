"""Regenerate the six public SDK packages' legal files into a new or empty directory."""
import argparse
import hashlib
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from extract_source import _check_output
from render_package_notices import render_package_notices

_HEADERS = {
    "build.rs": "build SQLCipher from",
    "src/vendored_engine_version.rs": "read engine versions from",
}
_NATIVE = "Sources/SQLCipher"


def _native_notice(amalgamation, license_text):
    _, *terms = license_text.rstrip(b"\n").splitlines()
    copyrights = {}
    versions = {}
    lines = iter(amalgamation.splitlines())
    for line in lines:
        if line.startswith((b"#define CIPHER_VERSION_NUMBER ", b"#define SQLITE_VERSION ")):
            _, macro, version = line.split()
            versions[macro] = version.strip(b'"').decode()
        if not (line.startswith(b"** Copyright (c) ") and line.endswith(b", ZETETIC LLC")):
            continue
        body = [next(lines, b"").removeprefix(b"**").removeprefix(b" ") for _ in terms]
        if body != terms or next(lines, None) != b"**" or next(lines, None) != b"*/":
            raise ValueError("SQLCipher amalgamation and LICENSE.md have different BSD terms")
        copyrights[line.removeprefix(b"** ").decode()] = None
    if not copyrights:
        raise ValueError("SQLCipher amalgamation has no ZETETIC copyright notices")
    return (
        f"## SQLCipher {versions[b'CIPHER_VERSION_NUMBER']} (SQLite {versions[b'SQLITE_VERSION']}) — BSD-3-Clause\n\n"
        "For binary distributions containing SQLCipher, reproduce the copyrights, conditions and disclaimer below "
        "in the documentation or other accompanying materials. The amalgamation carries the following additional "
        "copyright lines under the same terms:\n\n```text\n"
        + "\n".join(copyrights) + "\n\n" + license_text.decode().rstrip("\n") + "\n```\n"
    )


def regenerate_notices(pins, packages):
    system, core = pins["moot-system"], pins["moot-core"]
    sqlcipher = packages["ccstorlib-sqlcipher"]
    native = _native_notice(sqlcipher[f"{_NATIVE}/sqlite3.c"], sqlcipher[f"{_NATIVE}/LICENSE.md"])
    output = {}
    for name, files in sorted(packages.items()):
        sdk = core if name.removeprefix("ccstorlib-") in core else system
        for path, data in render_package_notices(files, sdk, native).items():
            output[f"crates/{name}/{path}"] = data
    for path, change in _HEADERS.items():
        header = f"// Modified by ccstorlib from MOOT System {system['tag']}: {change} the crate-local Sources directory.\n"
        output[f"crates/ccstorlib-sqlcipher/{path}"] = header.encode() + sqlcipher[path]
    return output


def _inputs(staged, prepared, pins):
    packages = {"ccstorlib": {
        "Cargo.toml": (_HERE / "Cargo.toml").read_bytes(),
        "LICENSE": (staged / "LICENSE").read_bytes(),
        "NOTICE": (staged / "NOTICE").read_bytes(),
    }}
    for directory in sorted((prepared / "crates").iterdir()):
        packages[directory.name] = {key: (directory / key).read_bytes() for key in ("Cargo.toml", "LICENSE", "NOTICE")}
    if len(packages) != 6:
        raise ValueError("expected five prepared support packages")
    sqlcipher = prepared / "crates/ccstorlib-sqlcipher"
    for key in (*_HEADERS, f"{_NATIVE}/sqlite3.c", f"{_NATIVE}/LICENSE.md"):
        data = (sqlcipher / key).read_bytes()
        if key not in _HEADERS and hashlib.sha256(data).hexdigest() != pins["moot-system"]["sqlcipher"]["packaged_sha256"][key]:
            raise ValueError(f"SQLCipher digest mismatch: {key}")
        packages[sqlcipher.name][key] = data
    return packages


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", required=True, type=Path)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        output = _check_output([args.system.resolve(), args.core.resolve()], args.output)
        pins = tomllib.loads((_HERE / "public-sdk.lock.toml").read_text())
        with tempfile.TemporaryDirectory() as scratch:
            staged, prepared = Path(scratch) / "staged", Path(scratch) / "prepared"
            python = [sys.executable, "-I", "-B"]
            subprocess.run([*python, _HERE / "extract.py", "--source", args.system, "--output", staged,
                            "--revision", pins["moot-system"]["commit"]], check=True)
            subprocess.run([*python, _HERE / "prepare_workspace.py", "--staged", staged, "--core", args.core,
                            "--output", prepared], check=True)
            files = regenerate_notices(pins, _inputs(staged, prepared, pins))
        for relative, data in sorted(files.items()):
            destination = output / relative
            destination.parent.mkdir(exist_ok=True, parents=True)
            with destination.open("xb") as handle:
                handle.write(data)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    _main()
