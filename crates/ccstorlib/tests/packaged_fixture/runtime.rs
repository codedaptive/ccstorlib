use ccstorlib::estate_encryption::{detect_estate_file_state, EstateFileState};
use ccstorlib::persistence_kit::{
    sqlite_open_v2, BackendConfiguration, ColumnDeclaration, EstateConfiguration,
    EstateEncryptionConfig, RowKey, SchemaDeclaration, SchemaLedgerVersion, SqliteStorage, Storage,
    StorageError, StorageResult, TableDeclaration, TypedValue,
};
use std::collections::BTreeMap;
use std::path::Path;

fn configuration(path: &str, encryption: EstateEncryptionConfig) -> EstateConfiguration {
    let mut config = EstateConfiguration::new(
        RowKey::nil(),
        BackendConfiguration::Sqlite {
            path: path.into(),
            busy_timeout_secs: 5.0,
        },
    );
    config.encryption_config = encryption;
    config
}

#[test]
fn admitted_storage_activates_writes_and_reopens() -> StorageResult<()> {
    let path = std::env::var("CONSUMER_DATA").unwrap();
    let config = configuration(&path, EstateEncryptionConfig::full_database());
    let schema = SchemaDeclaration::new(
        "consumer",
        1,
        vec![TableDeclaration::new(
            "records",
            vec![ColumnDeclaration::text("id"), ColumnDeclaration::text("value")],
            vec!["id".into()],
        )],
    );
    assert!(SqliteStorage::admit(config.clone())?.is_none());
    let fresh = SqliteStorage::new(config.clone())?;
    assert!(fresh.has_no_tables()?);
    assert_eq!(fresh.schema_ledger_version_for("consumer")?, SchemaLedgerVersion::Absent);
    assert!(!fresh.audit_table_exists()?);
    fresh.close()?;
    drop(fresh);

    let admitted = SqliteStorage::admit(config.clone())?.expect("fresh database must exist");
    assert_eq!(admitted.schema_ledger_version_for("consumer")?, SchemaLedgerVersion::Absent);
    assert!(matches!(admitted.open(&schema), Err(StorageError::BackendError { .. })));
    admitted.activate()?;
    admitted.open(&schema)?;
    assert!(!admitted.has_no_tables()?);
    assert!(admitted.audit_table_exists()?);
    assert_eq!(admitted.schema_ledger_version_for("other")?, SchemaLedgerVersion::Version(0));
    let row = BTreeMap::from([
        ("id".to_string(), TypedValue::Text("one".into())),
        ("value".to_string(), TypedValue::Text("preserved".into())),
    ]);
    admitted.row_store().insert("records", row.clone())?;
    admitted.close()?;
    drop(admitted);

    assert_eq!(detect_estate_file_state(Path::new(&path)), EstateFileState::Ciphertext);
    let reopened = SqliteStorage::admit(config)?.expect("written database must exist");
    reopened.open_existing(&schema)?;
    assert_eq!(reopened.schema_ledger_version_for("consumer")?, SchemaLedgerVersion::Version(1));
    let rows = reopened.row_store().query("records", None, &[], None, None)?;
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0].values, row);
    reopened.activate()?;
    reopened.close()
}

#[test]
fn foreign_database_is_refused_by_the_packaged_engine() -> StorageResult<()> {
    let path = format!("{}.foreign", std::env::var("CONSUMER_DATA").unwrap());
    let raw = sqlite_open_v2(&path, Default::default())?.unwrap();
    for (query, expected) in [
        ("SELECT sqlite_version()", "3.54.1"),
        ("PRAGMA cipher_version", "4.21.0 community"),
    ] {
        assert_eq!(raw.query_row(query, [], |row| row.get::<_, String>(0)).unwrap(), expected);
    }
    raw.execute_batch("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)").unwrap();
    drop(raw);

    let config = configuration(&path, EstateEncryptionConfig::off());
    let admitted = SqliteStorage::admit(config)?.expect("foreign database must exist");
    assert!(!admitted.has_no_tables()?);
    assert!(!admitted.audit_table_exists()?);
    assert_eq!(admitted.schema_ledger_version_for("consumer")?, SchemaLedgerVersion::Absent);
    admitted.activate()?;
    assert_eq!(
        admitted.open(&SchemaDeclaration::new("consumer", 1, vec![])),
        Err(StorageError::NotAPersistenceKitStore { location: path })
    );
    assert!(admitted.table_exists("unrelated")?);
    admitted.close()
}
