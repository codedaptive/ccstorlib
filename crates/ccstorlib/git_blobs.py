"""Read one commit of a local Git repository from its objects."""
import os
import re
import subprocess
import tempfile


def _check_revision(revision):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
        raise ValueError("revision must be a full lowercase commit SHA")
    return revision


def _git(repository, *args, stdin=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    result = subprocess.run(["git", "-C", str(repository), *args], stdin=stdin, capture_output=True, env=env)
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def _parse_tree(data):
    tree = {}
    for record in filter(None, data.split(b"\0")):
        meta, path = record.split(b"\t", 1)
        mode, _, oid = meta.decode("ascii").split()
        tree[path.decode("utf-8", "surrogateescape")] = (mode, oid)
    return tree


def _read(repository, oids):
    with tempfile.TemporaryFile() as request:
        request.write("".join(f"{oid}\n" for oid in oids).encode())
        request.seek(0)
        stream = _git(repository, "cat-file", "--batch", stdin=request)
    blobs, offset = {}, 0
    for oid in oids:
        end = stream.index(b"\n", offset)
        header = stream[offset:end].split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"object is not available locally: {oid}")
        offset = end + 1 + int(header[2])
        blobs[oid] = stream[end + 1:offset]
        offset += 1
    return blobs


def _repository_roots(repository):
    def ask(*args):
        return _git(repository, "rev-parse", *args).decode().strip()

    roots = [ask("--absolute-git-dir")]
    if ask("--is-bare-repository") == "false":
        roots.append(ask("--show-toplevel"))
    if not any(os.path.samefile(repository, root) for root in roots):
        raise ValueError("source must be the root of a Git repository")
    return [*roots, ask("--path-format=absolute", "--git-common-dir")]


def git_blobs(repository, revision):
    """Return the repository's own folders, the commit's tree and a reader of its blobs by object ID."""
    _check_revision(revision)
    roots = _repository_roots(repository)
    if _git(repository, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip() != revision:
        raise ValueError("revision is not a commit SHA")
    tree = _parse_tree(_git(repository, "ls-tree", "-r", "-z", "--full-tree", revision))
    return roots, tree, lambda oids: _read(repository, oids)
