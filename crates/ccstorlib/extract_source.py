"""Write the ccstorlib source packages into a new or empty directory."""
import os
from pathlib import Path

from git_blobs import git_blobs
from sdk_layout import sdk_layout

_BUILD_OLD = b'manifest_dir.join("..").join("Sources").join("SQLCipher")'
_BUILD_NEW = b'manifest_dir.join("Sources").join("SQLCipher")'


def _relocate_build_script(script):
    if script.count(_BUILD_OLD) != 1:
        raise ValueError("SQLCipher build.rs does not have the one expected source path")
    return script.replace(_BUILD_OLD, _BUILD_NEW)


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
    files[build_script] = _relocate_build_script(files[build_script])
    for name, data in files.items():
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "xb") as handle:
            handle.write(data)
    return roots, len(files)
