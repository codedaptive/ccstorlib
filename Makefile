CARGO ?= cargo
MANIFEST ?= Cargo.toml
PACKAGE ?= ccstorlib
TING_DIR = $(CURDIR)/.ccting
LIB := crates/ccstorlib
PYTHON_TESTS := $(addprefix $(LIB)/,$(addsuffix _tests.py,extract inspect_sdk extract_source sdk_layout git_blobs prepare_workspace package_manifest toml_output))
UNIT := $(PYTHON_TESTS) $(LIB)/tests/unit.rs
INTEGRATION := $(LIB)/tests/packaged_consumer.rs
export CCSTORLIB_MAKE_ROOT := $(CURDIR)
export CCSTORLIB_UNPACKED_CRATE DIR CLASS GROUP TEST_FILE
ifneq ($(origin CCSTORLIB_UNPACKED_SET),undefined)
export CCSTORLIB_UNPACKED_SET
endif
export CONSUMER_MANIFEST CONSUMER_TARGET CONSUMER_DATA NATIVE_TARGET

.PHONY: check clippy check-dir zone-check test-one zone-test-one test test-list clean tingclean
.PHONY: package package-list native-package consumer-inputs packaged-runtime packaged-installer

check:
	$(CARGO) clippy --offline --workspace --all-targets -- -D warnings

clippy: check

check-dir:
	@case "$$DIR" in .|crates|crates/|$(LIB)) ;; *) printf '%s\n' 'set DIR to ., crates or $(LIB)' >&2; exit 2 ;; esac

zone-check: check-dir
	$(CARGO) check --offline --all-targets $(if $(filter $(LIB),$(DIR)),-p ccstorlib,--workspace)

define counted
run_counted() { \
	out=$$("$$@" 2>&1) || { rc=$$?; printf '%s\n' "$$out" >&2; exit $$rc; }; \
	printf '%s\n' "$$out"; \
	printf '%s\n' "$$out" | rg -q '^(test result: ok\. [1-9][0-9]* passed;|Ran [1-9][0-9]* tests? in )' || \
		{ printf '%s\n' "no tests ran: $$*" >&2; exit 1; }; \
}
endef

test-one zone-test-one: check-dir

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
				if [ "$$file" = '$(INTEGRATION)' ]; then \
					test -f "$${CCSTORLIB_UNPACKED_CRATE:?supply unpacked ccstorlib outside the checkout}/Cargo.toml"; \
				fi; \
				name=$${file##*/}; \
				run_counted $(CARGO) test --offline -p ccstorlib --test "$${name%.rs}" $(CARGO_TEST_ARGS) ;; \
		esac; \
	done

test-list:
	@printf '%s\n' $(UNIT) $(INTEGRATION)
	$(CARGO) test --offline -p ccstorlib --test unit --test packaged_consumer -- --list

define render_consumer
import os, sys, tomllib
from pathlib import Path
lib = Path("$(LIB)").resolve()
sys.path.insert(0, str(lib))
from toml_output import toml_output
spec = tomllib.loads((lib / "tests/packaged_fixture/Cargo.toml").read_text())
manifest = Path(os.environ["CONSUMER_MANIFEST"])
if sys.argv[1] == "runtime":
    del spec["features"], spec["bin"]
else:
    del spec["test"]
    facade = tomllib.loads((manifest.parents[1] / "package/Cargo.toml").read_text())
    if "migrations" not in facade.get("features", {}):
        sys.exit("packaged installer NOT RUN: unpacked ccstorlib lacks the migrations feature")
with manifest.open("x") as output:
    output.write(toml_output(spec) + os.environ["CONSUMER_PATCH"])
endef

define verify_consumer
import json, os, sys
from collections import Counter
from pathlib import Path

def verify_sqlcipher(package, directory):
    if package["links"] is not None:
        sys.exit("ccstorlib-sqlcipher must not declare a second native link")
    scripts = [Path(t["src_path"]).resolve() for t in package["targets"] if "custom-build" in t["kind"]]
    if scripts != [directory / "build.rs"]:
        sys.exit(f"expected package-local SQLCipher build script, found {scripts}")
    for relative in ("build.rs", "LICENSE", "NOTICE", "LICENSES_THIRD_PARTY.md",
                     "Sources/SQLCipher/LICENSE.md", "Sources/SQLCipher/sqlite3.c",
                     "Sources/SQLCipher/include/sqlite3.h"):
        path = directory / relative
        if path.resolve() != path or not path.is_file() or not path.stat().st_size:
            sys.exit(f"missing, empty or non-local SQLCipher package file: {path}")

runtime = sys.argv[1] == "runtime"
scratch = Path(os.environ["CONSUMER_MANIFEST"]).resolve().parents[1]
expected = {"ccstorlib": scratch / "package"}
if "CCSTORLIB_UNPACKED_SET" in os.environ:
    expected.update((path.name, path) for path in (scratch / "support").iterdir())
missing = set(expected)
if runtime:
    missing.discard("ccstorlib-persistence-kit-schema-migrations")
graph = json.load(sys.stdin)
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
    missing.discard(name)
    if not package["source"] and not directory.is_relative_to(scratch):
        sys.exit(f"package outside consumer scratch: {directory}")
    for edge in [package, *package["dependencies"]]:
        if (edge["source"] or "").startswith("git+"):
            sys.exit(f"Git dependency: {edge['name']}")
        if edge.get("path") and not Path(edge["path"]).resolve().is_relative_to(scratch):
            sys.exit(f"dependency outside consumer scratch: {edge['path']}")
    if runtime and name.replace("-", "_").endswith("persistence_kit_schema_migrations"):
        sys.exit("runtime includes installer migrations")
    if name == "ccstorlib" and ("migrations" in features) == runtime:
        sys.exit(f"unexpected migrations feature selection for {sys.argv[1]}: {features}")
    if name in ("libsqlite3-sys", "ccstorlib-sqlcipher"):
        engines[name] += 1
    if name == "libsqlite3-sys":
        if package["links"] != "sqlite3" or "sqlcipher" not in features or "bundled" in features:
            sys.exit(f"unexpected SQLite engine configuration: {package['links']}, {features}")
    elif package["links"] in ("sqlite3", "sqlcipher"):
        sys.exit(f"unexpected SQLite link declaration: {name}")
    if name == "ccstorlib-sqlcipher":
        verify_sqlcipher(package, directory)
if missing:
    sys.exit(f"unresolved unpacked packages: {sorted(missing)}")
if engines != {"libsqlite3-sys": 1, "ccstorlib-sqlcipher": 1}:
    sys.exit(f"expected one SQLite sys crate and one SQLCipher wrapper, resolved {dict(engines)}")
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
    sys.exit(f"expected one SQLCipher build in the fresh runtime target, found {outputs}")
output = outputs[0]
directives = output.read_text().splitlines()
if "cargo:rustc-link-lib=static:+whole-archive=sqlcipher" not in directives:
    sys.exit("packaged SQLCipher build did not request its static archive")
archives = [output.parent / "out" / name for name in ("libsqlcipher.a", "sqlcipher.lib")]
if not any(path.is_file() and path.stat().st_size for path in archives):
    sys.exit(f"no SQLCipher archive built beside {output}")
if "CCSTORLIB_UNPACKED_SET" in os.environ:
    native = target.parents[1] / "support/ccstorlib-sqlcipher/Sources/SQLCipher"
    inputs = {Path(line.split("=", 1)[1]).resolve() for line in directives if line.startswith("cargo:rerun-if-changed=")}
    if not {native / "sqlite3.c", native / "include"} <= inputs:
        sys.exit(f"SQLCipher build did not register the package-local inputs under {native}")
endef

packaged-runtime: export VERIFY_NATIVE_BUILD = $(verify_native_build)
packaged-runtime: consumer-inputs
	@set -e; $(counted); \
	run_counted $(CARGO) test --locked $(consumer_args) --target-dir "$$CONSUMER_TARGET" --test runtime; \
	python3 -I -c "$$VERIFY_NATIVE_BUILD"

packaged-installer: consumer-inputs
	$(CARGO) check --locked $(consumer_args) --target-dir "$$CONSUMER_TARGET" --bin installer

package_args = --offline --allow-dirty --manifest-path "$(MANIFEST)" -p "$(PACKAGE)"

package package-list:
	$(CARGO) package $(package_args) $(if $(filter package-list,$@),--list)

native-package: PACKAGE = ccstorlib-sqlcipher
native-package:
	@set -e; mkdir "$${NATIVE_TARGET:?set NATIVE_TARGET to a new build directory}"; \
	$(CARGO) package $(package_args) --target-dir "$$NATIVE_TARGET"; \
	for file in LICENSE NOTICE LICENSES_THIRD_PARTY.md Sources/SQLCipher/LICENSE.md Sources/SQLCipher/sqlite3.c Sources/SQLCipher/include/sqlite3.h; do \
		test -s "$$NATIVE_TARGET/package/$(PACKAGE)"-*/"$$file" || { printf '%s\n' "missing from package: $$file" >&2; exit 1; }; \
	done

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
