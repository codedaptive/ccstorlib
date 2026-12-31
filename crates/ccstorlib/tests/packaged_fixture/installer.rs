use ccstorlib::persistence_kit::{
    sqlite_open_v2, BackendConfiguration, ColumnDeclaration, EstateConfiguration,
    EstateEncryptionConfig, Migration, RowKey, SchemaDeclaration, SchemaOperation, SqliteStorage,
    Storage, StorageError, StorageResult, TableDeclaration, TypedValue, STORAGE_LAYOUT_KIT_ID,
};
use ccstorlib::persistence_kit_schema_migrations::{
    migrate_schema, mint_schema_upgrade_admission, upgrade_storage_layout, SchemaMigrationError,
    SchemaUpgradeAdmission,
};
use std::collections::BTreeMap;

fn initialize_previous_version(config: EstateConfiguration, path: &str) -> StorageResult<()> {
    let storage = SqliteStorage::new(config)?;
    storage.open(&SchemaDeclaration::new(
        "consumer",
        1,
        vec![TableDeclaration::new(
            "records",
            vec![ColumnDeclaration::text("id"), ColumnDeclaration::text("value")],
            vec!["id".into()],
        )],
    ))?;
    storage.row_store().insert(
        "records",
        BTreeMap::from([
            ("id".into(), TypedValue::Text("one".into())),
            ("value".into(), TypedValue::Text("preserved".into())),
        ]),
    )?;
    storage.close()?;
    drop(storage);

    let raw = sqlite_open_v2(path, Default::default())?.unwrap();
    assert_eq!(
        raw.execute("DELETE FROM _storagekit_migrations WHERE kit_id = ?1", [STORAGE_LAYOUT_KIT_ID])
            .unwrap(),
        1
    );
    raw.execute_batch("ALTER TABLE _storagekit_audit DROP COLUMN reason").unwrap();
    Ok(())
}

#[test]
fn admitted_upgrade_preserves_the_previous_row() -> Result<(), SchemaMigrationError> {
    let path = std::env::var("CONSUMER_DATA").unwrap();
    let mut config = EstateConfiguration::new(
        RowKey::nil(),
        BackendConfiguration::Sqlite { path: path.clone(), busy_timeout_secs: 5.0 },
    );
    config.encryption_config = EstateEncryptionConfig::off();
    initialize_previous_version(config.clone(), &path)?;
    let score = ColumnDeclaration::int("score").with_default(TypedValue::Int(0));
    let target = SchemaDeclaration::new(
        "consumer",
        2,
        vec![TableDeclaration::new(
            "records",
            vec![ColumnDeclaration::text("id"), ColumnDeclaration::text("value"), score.clone()],
            vec!["id".into()],
        )],
    )
    .with_migrations(vec![Migration {
        from_version: 1,
        to_version: 2,
        operations: vec![SchemaOperation::AddColumn { table: "records".into(), column: score }],
    }]);

    let admitted = SqliteStorage::admit(config.clone())?.expect("previous database must exist");
    assert_eq!(admitted.current_schema_version_for("consumer")?, 1);
    assert_eq!(
        admitted.open_existing(&target),
        Err(StorageError::StorageLayoutRequiresMigration { stored_version: 0, current_version: 1 })
    );
    admitted.activate()?;
    let admission: SchemaUpgradeAdmission = mint_schema_upgrade_admission();
    let layout = upgrade_storage_layout(&admitted, Some(&admission))?;
    assert_eq!((layout.from_version, layout.to_version), (0, 1));
    assert_eq!(
        admitted.open_existing(&target),
        Err(StorageError::FrozenSchemaRequiresMigration {
            kit_id: "consumer".into(),
            stored_version: 1,
            declared_version: 2,
        })
    );
    migrate_schema(&admitted, &target, Some(&admission))?;
    admitted.close()?;
    drop(admitted);

    let reopened = SqliteStorage::admit(config)?.expect("upgraded database must exist");
    reopened.open_existing(&target)?;
    assert_eq!(reopened.current_schema_version_for(STORAGE_LAYOUT_KIT_ID)?, 1);
    assert_eq!(reopened.current_schema_version_for("consumer")?, 2);
    let rows = reopened.row_store().query("records", None, &[], None, None)?;
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0].get("id"), Some(&TypedValue::Text("one".into())));
    assert_eq!(rows[0].get("value"), Some(&TypedValue::Text("preserved".into())));
    assert_eq!(rows[0].get("score"), Some(&TypedValue::Int(0)));
    reopened.close()?;
    Ok(())
}
