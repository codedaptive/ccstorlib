CARGO ?= cargo
MANIFEST ?= Cargo.toml
PACKAGE ?= ccstorlib
TING_DIR = $(CURDIR)/.ccting
LIB := crates/ccstorlib
PYTHON_TESTS := $(addprefix $(LIB)/,$(addsuffix _tests.py,extract inspect_sdk sdk_exports extract_source sdk_layout git_blobs prepare_workspace package_manifest toml_output))
UNIT := $(PYTHON_TESTS) $(LIB)/tests/unit.rs
INTEGRATION := $(LIB)/tests/packaged_consumer.rs
export CCSTORLIB_MAKE_ROOT := $(CURDIR)
export DIR CLASS GROUP TEST_FILE
export CONSUMER_MANIFEST CONSUMER_TARGET CONSUMER_DATA

.PHONY: check clippy check-dir zone-check test-one zone-test-one test test-list clean tingclean
.PHONY: package package-list consumer-inputs packaged-runtime packaged-installer

check:
	$(CARGO) clippy --offline --workspace --all-targets --features ccstorlib/migrations -- -D warnings

clippy: check

check-dir:
	@case "$$DIR" in .|crates|crates/|$(LIB)) ;; *) printf '%s\n' 'set DIR to ., crates or $(LIB)' >&2; exit 2 ;; esac

zone-check: check-dir
	$(CARGO) check --offline --all-targets --features ccstorlib/migrations $(if $(filter $(LIB),$(DIR)),-p ccstorlib,--workspace)

define counted
run_counted() { \
	out=$$("$$@" 2>&1) || { rc=$$?; printf '%s\n' "$$out" >&2; exit $$rc; }; \
	printf '%s\n' "$$out"; \
	printf '%s\n' "$$out" | rg -q '^(test result: ok\. [1-9][0-9]* passed;|Ran [1-9][0-9]* tests? in )' || \
		{ printf '%s\n' "no tests ran: $$*" >&2; exit 1; }; \
}
endef

define unpack_packages
import os, sys, tarfile, tomllib
from pathlib import Path

def unpack(archive, destination):
    if archive.is_symlink() or not archive.is_file():
        sys.exit(f"expected regular Cargo archive: {archive}")
    top = destination.parent / archive.stem
    top.mkdir()
    options = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
    with tarfile.open(archive, "r:gz") as contents:
        for entry in contents:
            path = Path(entry.name)
            if (not entry.isfile() or len(path.parts) < 2 or path.parts[0] != archive.stem
                    or ".." in path.parts or "\\" in entry.name or ":" in entry.name
                    or (destination.parent / path).exists()):
                sys.exit(f"unsafe or duplicate entry in {archive}: {entry.name}")
            contents.extract(entry, destination.parent, **options)
    top.rename(destination)

def check_manifest(directory, name, version):
    manifest = tomllib.loads((directory / "Cargo.toml").read_text())
    package = manifest["package"]
    if (package["name"], package["version"]) != (name, version) or not (directory / "Cargo.toml.orig").is_file():
        sys.exit(f"expected unpacked {name} {version} at {directory}")
    if {"workspace", "patch", "replace"} & manifest.keys():
        sys.exit(f"unexpected workspace or overrides in {directory}")
    for scope in [manifest, *manifest.get("target", {}).values()]:
        for group in ("dependencies", "build-dependencies", "dev-dependencies"):
            for dep, spec in scope.get(group, {}).items():
                if isinstance(spec, dict) and ({"git", "path", "workspace"} & spec.keys() or "version" not in spec):
                    sys.exit(f"unnormalized dependency in {name}: {dep}")

packages = tomllib.loads(Path("Cargo.lock").read_text())["package"]
versions = {p["name"]: p["version"] for p in packages if "source" not in p}
if len(versions) != 7 or "ccstorlib" not in versions:
    sys.exit(f"expected seven ccstorlib workspace packages, got {versions}")
support = Path(os.environ["CCSTORLIB_UNPACKED_SET"])
facade = Path(os.environ["CCSTORLIB_UNPACKED_CRATE"])
if sys.argv[1]:
    archives = Path(sys.argv[1])
    expected = {archives / f"{name}-{version}.crate" for name, version in versions.items()}
    actual = set(archives.glob("*.crate"))
    if actual != expected:
        sys.exit(f"missing archives: {expected - actual}; unexpected archives: {actual - expected}")
    support.mkdir()
for name, version in versions.items():
    directory = facade if name == "ccstorlib" else support / name
    if sys.argv[1]:
        unpack(archives / f"{name}-{version}.crate", directory)
    check_manifest(directory, name, version)
endef

define prepare_packages
archives=; \
if [ -z "$${CCSTORLIB_UNPACKED_CRATE+x}$${CCSTORLIB_UNPACKED_SET+x}" ]; then \
	root=$$(mktemp -d "$${CCSTORLIB_MAKE_ROOT%/*}/ccstorlib-packages.XXXXXXXX"); \
	archives="$$root/target/package"; \
	printf 'Cargo archives: %s\n' "$$archives"; \
	$(CARGO) package --offline --workspace --no-verify --target-dir "$$root/target"; \
	export CCSTORLIB_UNPACKED_SET="$$root/unpacked" CCSTORLIB_UNPACKED_CRATE="$$root/unpacked/ccstorlib"; \
else \
	: "$${CCSTORLIB_UNPACKED_CRATE:?supply both unpacked inputs or neither}" "$${CCSTORLIB_UNPACKED_SET:?supply both unpacked inputs or neither}"; \
fi; \
python3 -I -B -c "$$UNPACK_PACKAGES" "$$archives"; \
printf 'CCSTORLIB_UNPACKED_CRATE=%s\nCCSTORLIB_UNPACKED_SET=%s\n' "$$CCSTORLIB_UNPACKED_CRATE" "$$CCSTORLIB_UNPACKED_SET"
endef

test-one zone-test-one: check-dir

test test-one zone-test-one: export UNPACK_PACKAGES = $(unpack_packages)
test test-one zone-test-one:
	@set -ef; $(counted); \
	case "$${GROUP:-$${CLASS:-unit}}" in \
		unit) files='$(UNIT)' ;; \
		integration) files='$(INTEGRATION)' ;; \
		all) files='$(UNIT) $(INTEGRATION)' ;; \
		*) printf '%s\n' 'use unit, integration or all' >&2; exit 2 ;; \
	esac; \
	if [ -n "$$TEST_FILE" ]; then \
		selected=; \
		for file in $$files; do \
			if [ "$$DIR" = '$(LIB)' ] && [ "$$file" = "$$TEST_FILE" ]; then selected=$$file; fi; \
		done; \
		files=$${selected:?TEST_FILE must match an exact file in the selected directory and group}; \
	fi; \
	for file in $$files; do \
		printf '%s\n' "$$file"; \
		case "$$file" in \
			*.py) run_counted python3 -I -B "$$file" ;; \
			*.rs) \
				features=; \
				if [ "$$file" = '$(INTEGRATION)' ]; then \
					$(prepare_packages); \
				else \
					features=--features=migrations; \
				fi; \
				name=$${file##*/}; \
				run_counted $(CARGO) test --offline -p ccstorlib $$features --test "$${name%.rs}" $(CARGO_TEST_ARGS) ;; \
		esac; \
	done

test-list:
	@printf '%s\n' $(UNIT) $(INTEGRATION)
	$(CARGO) test --offline -p ccstorlib --features migrations --test unit --test packaged_consumer -- --list

define render_consumer
import hashlib, os, sys, tomllib
from pathlib import Path
lib = Path("$(LIB)").resolve()
sys.path.insert(0, str(lib))
from toml_output import toml_output

def verify_digest(path, expected):
    if path.resolve() != path or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        sys.exit(f"missing, non-local or modified packaged input: {path}")

manifest = Path(os.environ["CONSUMER_MANIFEST"]).resolve()
scratch = manifest.parents[1]
lock = (lib / "public-sdk.lock.toml").read_bytes()
if (scratch / "package/public-sdk.lock.toml").read_bytes() != lock:
    sys.exit("packaged SDK lock differs from the pinned public lock")
pins = tomllib.loads(lock.decode())
system, core = pins["moot-system"], pins["moot-core"]
support = {path.name: path for path in (scratch / "support").iterdir()}
for name, directory in {"ccstorlib": scratch / "package", **support}.items():
    sdk = core if name.removeprefix("ccstorlib-") in core else system
    for original in [sdk["license"], *sdk["notices"]]:
        verify_digest(directory / Path(original).name, sdk["sha256"][original])
for relative, digest in system["sqlcipher"]["packaged_sha256"].items():
    verify_digest(support["ccstorlib-sqlcipher"] / relative, digest)
amalgamation = support["ccstorlib-sqlcipher"] / "Sources/SQLCipher/sqlite3.c"
if amalgamation.stat().st_size != system["sqlcipher"]["amalgamation_bytes"]:
    sys.exit(f"wrong packaged SQLCipher amalgamation size: {amalgamation.stat().st_size}")

spec = tomllib.loads((lib / "tests/packaged_fixture/Cargo.toml").read_text())
spec["test"] = [test for test in spec["test"] if test["name"] == sys.argv[1]]
if sys.argv[1] == "runtime":
    del spec["features"]
spec["patch"] = {"crates-io": {name: {"path": f"../support/{name}"} for name in support}}
with manifest.open("x") as output:
    output.write(toml_output(spec))
endef

define verify_consumer
import json, os, sys, tomllib
from collections import Counter
from pathlib import Path

runtime = sys.argv[1] == "runtime"
fixture = Path(os.environ["CONSUMER_MANIFEST"]).resolve().parent
scratch = fixture.parent
pins = tomllib.loads(Path("$(LIB)/public-sdk.lock.toml").read_text())
workspace = pins["moot-system"]["workspace"]["dependencies"]
versions = {"ccstorlib-" + name: spec["version"] for sdk in pins.values()
            for name, spec in sdk.items() if isinstance(spec, dict) and "version" in spec}
expected = {name: scratch / "support" / name for name in versions}
expected["ccstorlib"] = scratch / "package"
missing = set(expected)
if runtime:
    missing.remove("ccstorlib-persistence-kit-schema-migrations")
graph = json.load(sys.stdin)
if Path(graph["workspace_root"]).resolve() != fixture or Path(graph["target_directory"]).resolve() != fixture / "target":
    sys.exit("consumer did not resolve in its independent workspace and build directory")
resolved = {node["id"]: node["features"] for node in graph["resolve"]["nodes"]}
engines = Counter()
for package in graph["packages"]:
    if package["id"] not in resolved:
        continue
    name = package["name"]
    features = resolved[package["id"]]
    directory = Path(package["manifest_path"]).resolve().parent
    if name in expected and (package["source"] or directory != expected[name]):
        sys.exit(f"did not resolve unpacked {name}: {directory}")
    if name in versions and (package["version"] != versions[name] or features):
        sys.exit(f"unexpected SDK version or enabled features: {name} {package['version']} {features}")
    missing.discard(name)
    if not package["source"] and not directory.is_relative_to(scratch):
        sys.exit(f"package outside consumer scratch: {directory}")
    for edge in [package, *package["dependencies"]]:
        if (edge["source"] or "").startswith("git+"):
            sys.exit(f"Git dependency: {edge['name']}")
        if edge.get("path") and (name in expected or not Path(edge["path"]).resolve().is_relative_to(scratch)):
            sys.exit(f"unexpected path dependency in {name}: {edge['path']}")
    if runtime and name.replace("-", "_").endswith("persistence_kit_schema_migrations"):
        sys.exit("runtime includes installer migrations")
    if name == "ccstorlib":
        if package["features"] != {"default": [], "migrations": ["dep:persistence_kit_schema_migrations"]}:
            sys.exit(f"unexpected facade features: {package['features']}")
        if ("migrations" in features) == runtime:
            sys.exit(f"unexpected migrations feature selection for {sys.argv[1]}: {features}")
    if name in ("rusqlite", "libsqlite3-sys", "ccstorlib-sqlcipher"):
        engines[name] += 1
    if name in versions:
        for dep in package["dependencies"]:
            sdk = workspace.get(dep["name"])
            if sdk and (dep["uses_default_features"] != sdk.get("default-features", True)
                        or set(dep["features"]) != set(sdk["features"])):
                sys.exit(f"{name} diverges from the SDK workspace dependency: {dep['name']}")
    if name == "rusqlite":
        sdk = workspace[name]
        if (not package["version"].startswith(sdk["version"] + ".") or not set(sdk["features"]) <= set(features)
                or "default" in features or "bundled" in features):
            sys.exit(f"unexpected rusqlite resolution: {package['version']} {features}")
    if name == "libsqlite3-sys":
        if package["links"] != "sqlite3" or "sqlcipher" not in features or "bundled" in features:
            sys.exit(f"unexpected SQLite engine configuration: {package['links']}, {features}")
    elif package["links"] in ("sqlite3", "sqlcipher"):
        sys.exit(f"unexpected SQLite link declaration: {name}")
    if name == "ccstorlib-sqlcipher":
        scripts = [Path(t["src_path"]).resolve() for t in package["targets"] if "custom-build" in t["kind"]]
        if package["links"] is not None or scripts != [directory / "build.rs"]:
            sys.exit(f"unexpected native link or non-local SQLCipher build script: {package['links']} {scripts}")
if missing:
    sys.exit(f"unresolved unpacked packages: {sorted(missing)}")
if engines != {"rusqlite": 1, "libsqlite3-sys": 1, "ccstorlib-sqlcipher": 1}:
    sys.exit(f"expected one SQLite engine, resolved {dict(engines)}")
endef

packaged-runtime: mode = runtime
packaged-installer: mode = installer
consumer_args = --offline --manifest-path "$$CONSUMER_MANIFEST" --no-default-features $(if $(filter installer,$(mode)),--features installer)
consumer-inputs: export RENDER_CONSUMER = $(render_consumer)
consumer-inputs: export VERIFY_CONSUMER = $(verify_consumer)
consumer-inputs:
	@set -e; : "$${CONSUMER_MANIFEST:?missing fixture manifest}" "$${CONSUMER_DATA:?missing fixture data path}"; \
	mkdir "$${CONSUMER_TARGET:?missing fixture target}"; \
	python3 -I -B -c "$$RENDER_CONSUMER" "$(mode)"; \
	graph=$$(CARGO_TARGET_DIR="$$CONSUMER_TARGET" $(CARGO) metadata --format-version 1 $(consumer_args)); \
	printf '%s\n' "$$graph" | python3 -I -c "$$VERIFY_CONSUMER" "$(mode)"

define verify_native_build
import os, sys
from pathlib import Path
target = Path(os.environ["CONSUMER_TARGET"]).resolve()
outputs = list(target.rglob("build/ccstorlib-sqlcipher-*/output"))
if len(outputs) != 1:
    sys.exit(f"expected one SQLCipher build in the fresh consumer target, found {outputs}")
output = outputs[0]
directives = output.read_text().splitlines()
if "cargo:rustc-link-lib=static:+whole-archive=sqlcipher" not in directives:
    sys.exit("packaged SQLCipher build did not request its static archive")
archives = [output.parent / "out" / name for name in ("libsqlcipher.a", "sqlcipher.lib")]
if not any(path.is_file() and path.stat().st_size for path in archives):
    sys.exit(f"no SQLCipher archive built beside {output}")
native = target.parents[1] / "support/ccstorlib-sqlcipher/Sources/SQLCipher"
inputs = {Path(line.split("=", 1)[1]).resolve() for line in directives if line.startswith("cargo:rerun-if-changed=")}
if not {native / "sqlite3.c", native / "include"} <= inputs:
    sys.exit(f"SQLCipher build did not register the package-local inputs under {native}")
endef

packaged-runtime packaged-installer: export VERIFY_NATIVE_BUILD = $(verify_native_build)
packaged-runtime packaged-installer: consumer-inputs
	@set -e; $(counted); \
	run_counted $(CARGO) test --locked $(consumer_args) --target-dir "$$CONSUMER_TARGET" --test $(mode); \
	python3 -I -c "$$VERIFY_NATIVE_BUILD"

package_args = --offline --allow-dirty --manifest-path "$(MANIFEST)" -p "$(PACKAGE)"

package package-list:
	$(CARGO) package $(package_args) $(if $(filter package-list,$@),--list)

clean:
	@if [ ! -d "$(CURDIR)/target" ] || [ -L "$(CURDIR)/target" ]; then echo "clean: no build output owned by $(CURDIR); nothing removed"; exit 0; fi; \
	env -u CARGO_TARGET_DIR $(CARGO) clean --manifest-path "$(CURDIR)/Cargo.toml"

tingclean:
	@if [ ! -d "$(TING_DIR)" ] || [ -L "$(TING_DIR)" ]; then echo "tingclean: no Ting index owned by $(CURDIR); nothing removed"; exit 0; fi; \
	if command -v ccting >/dev/null 2>&1; then ccting project remove "$(CURDIR)" >/dev/null 2>&1 || true; fi; \
	cd "$(TING_DIR)" || exit 1; n=0; bytes=0; \
	for f in ccting.db ccting.db-shm ccting.db-wal ccting-search*.db ccting-search*.db-shm ccting-search*.db-wal; do \
		[ -f "$$f" ] && [ ! -L "$$f" ] || continue; \
		b=$$(wc -c < "$$f"); rm -f "$$f" || exit 1; n=$$((n + 1)); bytes=$$((bytes + b)); \
	done; \
	echo "tingclean: removed $$n Ting files from $(TING_DIR), $$bytes bytes reclaimed"
