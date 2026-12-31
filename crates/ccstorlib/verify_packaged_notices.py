import hashlib
import tomllib
from pathlib import Path


def _verify_digests(directory, digests):
    for relative, expected in digests.items():
        path = directory / relative
        if path.resolve() != path or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"missing, non-local or modified packaged input: {path}")
    return len(digests)


def verify_packaged_notices(packages, lock_path):
    lock = lock_path.read_bytes()
    pins = tomllib.loads(lock.decode())
    system, core = pins["moot-system"], pins["moot-core"]
    notices = pins["packaged_notice_sha256"]
    if set(notices) != set(packages):
        raise ValueError("packaged notice inventory differs from the SDK lock")
    facade_lock = packages["ccstorlib"] / "public-sdk.lock.toml"
    if facade_lock.resolve() != facade_lock or not facade_lock.is_file() or facade_lock.read_bytes() != lock:
        raise ValueError("packaged SDK lock differs from the pinned public lock")

    checked = 0
    for name, directory in packages.items():
        sdk = core if name.removeprefix("ccstorlib-") in core else system
        originals = [sdk["license"], *sdk["notices"]]
        if set(notices[name]) != {Path(original).name for original in originals}:
            raise ValueError(f"incomplete packaged notice inventory for {name}")
        checked += _verify_digests(directory, notices[name])

    sqlcipher = packages["ccstorlib-sqlcipher"]
    native = _verify_digests(sqlcipher, system["sqlcipher"]["packaged_sha256"])
    size = (sqlcipher / "Sources/SQLCipher/sqlite3.c").stat().st_size
    if size != system["sqlcipher"]["amalgamation_bytes"]:
        raise ValueError(f"wrong packaged SQLCipher amalgamation size: {size}")
    return checked, native
