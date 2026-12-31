<img src="docs/assets/ccstorlib-hero.png" alt="Code Chi ccstorlib. One storage API for every tool." width="100%">

# Code Chi storage library (ccstorlib)

[![crates.io](https://img.shields.io/crates/v/ccstorlib.svg)](https://crates.io/crates/ccstorlib)
[![API documentation](https://docs.rs/ccstorlib/badge.svg)](https://docs.rs/ccstorlib/)

`ccstorlib` gives Rust applications encrypted SQLite storage through a single
Cargo dependency. Your application defines the tables and columns. The library
opens the database, checks its identity and schema, and lets you read and write
typed rows in transactions.

Use `ccstorlib` directly when you want to control database configuration and
access. For the database conventions shared by Code Chi servers, see
[`ccsrv-db` in the server library](https://github.com/codedaptive/ccsrvlib).

See the [Code Chi product table](https://github.com/codedaptive/ccvcslib#how-it-fits-code-chi) for a guide to the tools in the family.

## Add it to a Rust project

```sh
cargo add ccstorlib
```

The crate re-exports two modules from the public MOOT SDK:

- [`persistence_kit`](https://docs.rs/ccstorlib-persistence-kit/) — Configure storage, declare a schema, open a database and query or update rows.
- [`estate_encryption`](https://docs.rs/ccstorlib-estate-encryption/) — Inspect a database file's encryption state and work with encryption keys.

The native SQLCipher sources ship with the supporting crates. You do not need
to add a separate SQLite engine or check out the MOOT SDK.

## Open a fresh encrypted store

This example takes a path for a **new** database. It creates the store with
full-database encryption, checks that it has no tables and closes it.

```rust
use ccstorlib::persistence_kit::{
    BackendConfiguration, EstateConfiguration, EstateEncryptionConfig,
    RowKey, SqliteStorage, Storage, StorageResult,
};

fn create_store(path: &str) -> StorageResult<()> {
    let mut config = EstateConfiguration::new(
        RowKey::nil(),
        BackendConfiguration::Sqlite {
            path: path.into(),
            busy_timeout_secs: 5.0,
        },
    );
    config.encryption_config = EstateEncryptionConfig::full_database();

    let store = SqliteStorage::new(config)?;
    assert!(store.has_no_tables()?);
    store.close()?;
    Ok(())
}
```

For a complete write and read, see the [packaged runtime test](crates/ccstorlib/tests/packaged_fixture/runtime.rs).
It declares a table, writes a row, closes the encrypted database and checks the
exact row after reopening it. A second case shows how the library refuses an
unrelated SQLite database without removing its tables.

The application owns its schema. Use `open_existing` when you expect an
existing store. A schema mismatch is not a reason to discard user data.
`ccstorlib` does not include a schema upgrade utility.

## Verify a checkout

Use stable Rust, Make, Python 3.11 or later, ripgrep, a C toolchain and Perl.
On Windows, use the MSVC toolchain and Strawberry Perl. From the repository
root, fetch the locked dependencies before running the offline checks:

```sh
cargo fetch --locked
make test GROUP=unit JIN=0
make test GROUP=integration JIN=0
```

The integration command runs the runtime test above. It builds an independent
consumer from unpacked crates, supplies a disposable database path and checks
that the build uses the packaged SQLCipher sources and a single SQLite engine.

## Source and licensing

`ccstorlib` is versioned independently of the public MOOT SDK. The
[SDK lockfile](crates/ccstorlib/public-sdk.lock.toml) records the source
revisions and hashes. See [crates.io](https://crates.io/crates/ccstorlib) for
published versions.

This distribution uses the Apache 2.0 option for MOOT code. See the
[license](crates/ccstorlib/LICENSE), [notice](crates/ccstorlib/NOTICE) and
[third-party notices](crates/ccstorlib/LICENSES_THIRD_PARTY.md). The
[SQLCipher notices](crates/ccstorlib-sqlcipher/LICENSES_THIRD_PARTY.md) include
additional BSD redistribution terms.
