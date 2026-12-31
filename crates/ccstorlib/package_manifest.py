from copy import deepcopy


_CORE = {"substrate-types", "intellectus-lib"}
_CORE_SOURCE = "https://github.com/codedaptive/moot-core"


def _support_name(name):
    if not name or not name.isascii() or not all(c.isalnum() or c in "-_" for c in name):
        raise ValueError(f"invalid support package name: {name!r}")
    return "ccstorlib-" + name.replace("_", "-")


def _inherit(alias, member, workspace):
    if alias not in workspace or member.keys() - {"workspace", "features", "optional"}:
        raise ValueError(f"unresolved workspace dependency: {alias}")
    base = workspace[alias]
    spec = {"version": base} if isinstance(base, str) else deepcopy(base)
    if "features" in member:
        spec.setdefault("features", []).extend(member["features"])
    if "optional" in member:
        spec["optional"] = member["optional"]
    return spec


def _resolve_source(name, spec, versions):
    if "git" in spec:
        if name not in _CORE or spec["git"] != _CORE_SOURCE or spec.get("tag") != "v1.2.0":
            raise ValueError(f"unapproved Git dependency: {name}")
        del spec["git"], spec["tag"]
    if spec.keys() & {"workspace", "branch", "rev", "tag"}:
        raise ValueError(f"unresolved dependency source: {name}")
    if name in versions:
        package = _support_name(name)
        spec.update(package=package, path=f"../{package}", version=f"={versions[name]}")
    elif "path" in spec or "version" not in spec:
        raise ValueError(f"missing support package: {name}")


def _dependencies(entries, versions, workspace):
    for alias, spec in entries.items():
        if isinstance(spec, str):
            continue
        if spec.get("workspace") is True:
            spec = entries[alias] = _inherit(alias, spec, workspace)
        _resolve_source(spec.get("package", alias), spec, versions)


def _production_dependencies(section, versions, workspace):
    section.pop("dev-dependencies", None)
    for key in ("dependencies", "build-dependencies"):
        _dependencies(section.get(key, {}), versions, workspace)


def package_manifest(upstream, versions, workspace):
    manifest = deepcopy(upstream)
    for key in ("test", "bench", "dev-dependencies", "workspace"):
        manifest.pop(key, None)
    package = manifest["package"]
    original = package["name"]
    for key in ("publish", "metadata", "exclude", "readme", "license-file", "authors", "repository",
                "homepage", "documentation", "keywords"):
        package.pop(key, None)
    package["name"] = _support_name(original)
    license_terms = package.setdefault("license", "Apache-2.0")
    # Distribute the three dual-licensed SDK packages under the included Apache terms.
    if original in {"persistence-kit", "intellectus-lib", "substrate-types"} and license_terms == "MIT OR Apache-2.0":
        package["license"] = "Apache-2.0"
    package["description"] = "Storage support library for ccstorlib"
    include = ["src/**", "LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md", "build.rs"]
    if "example" in manifest:
        include.append("examples/**")
    if original == "sqlcipher":
        wrapper = f"({license_terms})" if " OR " in license_terms else license_terms
        package["license"] = f"{wrapper} AND BSD-3-Clause"
        package["description"] = "Native encrypted database engine for ccstorlib"
        include.append("Sources/SQLCipher/**")
    package["include"] = include
    lib = manifest.setdefault("lib", {})
    lib.setdefault("name", original.replace("-", "_"))
    lib.update(test=False, doctest=False)
    _production_dependencies(manifest, versions, workspace)
    for target in manifest.get("target", {}).values():
        _production_dependencies(target, versions, workspace)
    return manifest
