"""Write the ccstorlib source packages into a new or empty directory."""
import hashlib
import os
import tomllib
from pathlib import Path

from git_blobs import git_blobs
from sdk_layout import sdk_layout
from verify_upstream_notices import verify_upstream_notices

_BUILD_OLD = b'manifest_dir.join("..").join("Sources").join("SQLCipher")'
_BUILD_NEW = b'manifest_dir.join("Sources").join("SQLCipher")'
_VERSION_SOURCE = "packages/libs/SQLCipher/rust/src/vendored_engine_version.rs"
_VERSION_OLD = b'join("../Sources/SQLCipher")'
_VERSION_NEW = b'join("Sources/SQLCipher")'


def _pinned_digests(revision, originals=None):
    """Return the pinned public commit's SQLCipher digests after checking any given notices, else None."""
    system = tomllib.loads(Path(__file__).with_name("public-sdk.lock.toml").read_text())["moot-system"]
    if revision != system["commit"]:
        return None
    if originals is not None:
        verify_upstream_notices(system, originals)
    return system["sqlcipher"]


def _relocate_sources(files, build_script, digests):
    """Point the SQLCipher source paths inside the crate, checking each original against any locked digest."""
    if digests and _VERSION_SOURCE not in files:
        raise ValueError(f"{_VERSION_SOURCE} is missing from the pinned revision")
    changes = [(build_script, _BUILD_OLD, _BUILD_NEW, "original_build_sha256")]
    if _VERSION_SOURCE in files:
        changes.append((_VERSION_SOURCE, _VERSION_OLD, _VERSION_NEW, "original_engine_version_sha256"))
    for name, old, new, key in changes:
        if digests and hashlib.sha256(files[name]).hexdigest() != digests[key]:
            raise ValueError(f"{name} differs from the pinned original")
        if files[name].count(old) != 1:
            raise ValueError(f"{name} does not have the one expected source path")
        files[name] = files[name].replace(old, new)


def _within(path, base):
    return base.exists() and any(part.exists() and os.path.samefile(part, base) for part in (path, *path.parents))


def _check_output(roots, output):
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ValueError("output must be a new or empty directory")
    target = output.resolve()
    if any(_within(target, Path(root)) or _within(Path(root), target) for root in roots):
        raise ValueError("output overlaps the source repository")
    return target


def extract_source(source, output, revision):
    """Stage the packages of one commit and return the crate roots and the file count."""
    repository_roots, tree, read = git_blobs(source, revision)
    target = _check_output(repository_roots, output)
    roots, _, staged, build_script = sdk_layout(tree, read)
    blobs = read([tree[path][1] for path in staged.values()])
    files = {name: blobs[tree[path][1]] for name, path in staged.items()}
    _relocate_sources(files, build_script, _pinned_digests(revision, files))
    for name, data in files.items():
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "xb") as handle:
            handle.write(data)
    return roots, len(files)
