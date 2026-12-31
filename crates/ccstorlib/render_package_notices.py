"""Render one distribution's notices from its prepared package and public SDK provenance."""
import json
import tomllib

_SEPARATE = "SQLCipher source is distributed separately in `ccstorlib-sqlcipher`, not in this archive."
_NO_ENGINE = (
    "This crate does not bundle SQLCipher or depend on it. The SQLCipher notice below applies only "
    "when distributing the wider storage stack with that engine."
)
_BUNDLED = (
    "ccstorlib modified `build.rs` and `src/vendored_engine_version.rs` to locate SQLCipher within this crate. "
    "The native files in `Sources/SQLCipher` are unchanged from MOOT System. `Sources/SQLCipher/LICENSE.md` "
    "contains the native license. The wrapper uses Apache-2.0. The build requests vendored OpenSSL through "
    "`openssl-sys`; that dependency is not included as source in this archive. Retain the applicable OpenSSL "
    "license and notices when distributing linked binaries."
)
_FACADE = (
    "This facade depends on separately packaged MOOT System and MOOT Core components. "
    "It contains the public SDK pins, not the support crates’ source trees."
)
_MODIFICATIONS = {
    "estate-encryption": (" and dependency resolution", _SEPARATE),
    "intellectus-lib": ("", _NO_ENGINE),
    "persistence-kit": (" and dependency resolution", _SEPARATE),
    "sqlcipher": (" with crate-local SQLCipher sources", _BUNDLED),
    "substrate-types": ("", _NO_ENGINE),
}


def _attribution(name, upstream):
    heading, distribution, trademark, _ = upstream.decode().split("\n\n", 3)
    _, credit = heading.split("\n", 1)
    notice = (
        f"{name}\nModified by ccstorlib: upstream attribution adapted for this package.\n\n"
        f"{credit}\n\n{distribution}\n{trademark.partition('. ')[0]}.\n\n"
        "See LICENSES_THIRD_PARTY.md for sources, modifications and native notices.\n"
    )
    return distribution.partition(" is distributed")[0], notice.encode()


def render_package_notices(files, sdk, native_notice):
    manifest = files["Cargo.toml"].decode()
    package = tomllib.loads(manifest)["package"]
    name = package["name"]
    project, notice = _attribution(name, files["NOTICE"])
    result = {"LICENSE": files["LICENSE"], "NOTICE": notice}
    source, scope = _FACADE, _SEPARATE
    if name != "ccstorlib":
        key = name.removeprefix("ccstorlib-")
        suffix, scope = _MODIFICATIONS[key]
        origin = f"{project} {sdk['tag']}"
        root = sdk[key]["manifest"].removesuffix("/Cargo.toml")
        url = f"{sdk['repository']}/tree/{sdk['commit']}/{root}"
        modification = f"Modified by ccstorlib from {origin} for namespaced packaging{suffix}."
        source = f"Rust source: [{origin}]({url}) at `{sdk['commit']}`.\n\nCargo.toml: {modification}"
        section, rest = manifest.split("\n\n", 1)
        metadata = f"[package.metadata.ccstorlib]\nmodification = {json.dumps(modification)}"
        result["Cargo.toml"] = f"{section}\n\n{metadata}\n\n{rest}".encode()
    result["LICENSES_THIRD_PARTY.md"] = (
        f"# Third-party notices for {name}\n\n"
        f"Modified by ccstorlib for this distribution of the public MOOT SDK {sdk['tag']}.\n\n"
        f"{source}\n\n{scope}\n\n"
        f"Package license expression: `{package['license']}`. This distribution uses Apache-2.0 for MOOT material "
        "(see `LICENSE` and `NOTICE`). Dependencies fetched separately by Cargo have their own terms. "
        "These notices do not enumerate every dependency of a downstream binary.\n\n"
        f"{native_notice}"
    ).encode()
    return result
