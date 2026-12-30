use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicUsize, Ordering};

static NEXT: AtomicUsize = AtomicUsize::new(0);

struct Scratch(PathBuf);

impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "ccstorlib-consumer-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}

impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn copy_package(from: &Path, to: &Path) {
    fs::create_dir(to).unwrap();
    for entry in fs::read_dir(from).unwrap() {
        let entry = entry.unwrap();
        let kind = entry.file_type().unwrap();
        let target = to.join(entry.file_name());
        if kind.is_dir() {
            copy_package(&entry.path(), &target);
        } else {
            assert!(kind.is_file(), "package contains a non-regular entry: {:?}", entry.path());
            fs::copy(entry.path(), target).unwrap();
        }
    }
}

fn stage_package(root: &Path, source: &Path, destination: &Path) {
    let package = source.canonicalize().unwrap_or_else(|e| panic!("{source:?}: {e}"));
    assert!(!package.starts_with(root), "package inside checkout: {package:?}");
    assert!(
        package.join("Cargo.toml").is_file() && package.join("Cargo.toml.orig").is_file(),
        "expected unpacked .crate contents at {package:?}"
    );
    copy_package(&package, destination);
}

fn packaged_consumer(target: &str) {
    let root = PathBuf::from(std::env::var_os("CCSTORLIB_MAKE_ROOT").unwrap())
        .canonicalize().unwrap();
    let scratch = Scratch::new();
    let package = root.join(std::env::var_os("CCSTORLIB_UNPACKED_CRATE").unwrap());
    stage_package(&root, &package, &scratch.0.join("package"));
    let mut patches = String::new();
    if let Some(set) = std::env::var_os("CCSTORLIB_UNPACKED_SET") {
        assert!(!set.is_empty(), "CCSTORLIB_UNPACKED_SET requires a directory");
        let set = root.join(set);
        let support = scratch.0.join("support");
        fs::create_dir(&support).unwrap();
        patches.push_str("\n[patch.crates-io]\n");
        let migrations = "ccstorlib-persistence-kit-schema-migrations";
        for name in [
            "ccstorlib-estate-encryption",
            "ccstorlib-intellectus-lib",
            "ccstorlib-persistence-kit",
            "ccstorlib-sqlcipher",
            "ccstorlib-substrate-types",
            migrations,
        ] {
            let source = set.join(name);
            if name == migrations && !source.try_exists().unwrap() {
                continue;
            }
            stage_package(&root, &source, &support.join(name));
            patches.push_str(&format!("{name} = {{ path = \"../support/{name}\" }}\n"));
        }
    }
    let fixture = scratch.0.join(target);
    fs::create_dir(&fixture).unwrap();
    let (name, contents) = match target {
        "packaged-runtime" => ("runtime.rs", include_str!("packaged_fixture/runtime.rs")),
        "packaged-installer" => ("installer.rs", include_str!("packaged_fixture/installer.rs")),
        _ => panic!("unknown consumer: {target}"),
    };
    fs::write(fixture.join(name), contents).unwrap();
    let status = Command::new("make")
        .arg("-C").arg(root)
        .arg(target)
        .env("CONSUMER_PATCH", patches)
        .env("CONSUMER_MANIFEST", fixture.join("Cargo.toml"))
        .env("CONSUMER_TARGET", fixture.join("target"))
        .env("CONSUMER_DATA", scratch.0.join("estate.sqlite"))
        .status().unwrap();
    assert!(status.success(), "{target} failed: {status}");
}

#[test]
fn packaged_runtime() {
    packaged_consumer("packaged-runtime");
}

#[test]
fn packaged_installer_export() {
    packaged_consumer("packaged-installer");
}
