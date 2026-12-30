use ccstorlib::estate_encryption::{detect_estate_file_state, EstateFileState};
use ccstorlib::persistence_kit::{
    BackendConfiguration, ColumnDeclaration, EstateConfiguration, EstateEncryptionConfig,
    SchemaDeclaration, SchemaLedgerVersion, SqliteStorage, Storage, StorageResult, TableDeclaration,
    TypedValue,
};
use std::collections::BTreeMap;
use std::path::Path;

#[test]
fn admitted_storage_activates_writes_and_reopens() -> StorageResult<()> {
    let path = std::env::var("CONSUMER_DATA").unwrap();
    let mut config = EstateConfiguration::new(
        Default::default(),
        BackendConfiguration::Sqlite {
            path: path.clone(),
            busy_timeout_secs: 5.0,
        },
    );
    config.encryption_config = EstateEncryptionConfig::full_database();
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
