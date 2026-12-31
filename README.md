<img src="docs/assets/ccstorlib-hero.png" alt="Code Chi ccstorlib. One storage API for every tool." width="100%">

# ccstorlib

Rust storage components for Code Chi, packaged from the public MOOT SDK 1.2.0.
The library exposes Storage and Estate Encryption through two Rust modules.
Applications own their schema and decide when to rebuild derived data.

## Use the library

Add the following dependency to Cargo.toml once the release is on crates.io.

```toml
[dependencies]
ccstorlib = { version = "1.0.0", default-features = false }
```

```rust
use ccstorlib::{estate_encryption, persistence_kit};
```

The [runtime example](crates/ccstorlib/tests/packaged_fixture/runtime.rs)
creates a new SQLite database, writes a row, closes the database and reads
the row back. It also checks database identity. Run it on disposable data.
This distribution includes no schema upgrade utility.

## Verify a checkout

Use stable Rust, Make, Python 3.11 or later, ripgrep, a C toolchain and Perl.
On Windows, use the MSVC toolchain and Strawberry Perl. After fetching Cargo
dependencies, run the checks from the repository root.

```sh
make test GROUP=unit JIN=0
make test GROUP=integration JIN=0
```

The integration test builds an independent consumer from the packaged crates.
It verifies the native SQLCipher inputs and checks that one SQLite engine is linked.

## Provenance and redistribution

[SDK versions and hashes](crates/ccstorlib/public-sdk.lock.toml) identify the
public source revisions. The distribution uses the Apache 2.0 option for MOOT
code. See the [license](crates/ccstorlib/LICENSE), [notice](crates/ccstorlib/NOTICE)
and [third-party notices](crates/ccstorlib/LICENSES_THIRD_PARTY.md).
The [SQLCipher package](crates/ccstorlib-sqlcipher/LICENSES_THIRD_PARTY.md)
includes additional BSD terms for redistribution.
