use ccstorlib::estate_encryption::InstallKeyBackup;
use ccstorlib::persistence_kit::{BackendConfiguration, EstateConfiguration, RowKey};

#[test]
fn runtime_exports_share_the_sdk_install_key_backup_type() {
    let config: persistence_kit::EstateConfiguration = EstateConfiguration::new(
        RowKey::nil(),
        BackendConfiguration::Sqlite {
            path: "estate.sqlite".into(),
            busy_timeout_secs: 5.0,
        },
    )
    .with_install_key_backup(InstallKeyBackup::Directory("backup".into()));

    assert_eq!(
        config.install_key_backup,
        Some(estate_encryption::InstallKeyBackup::Directory("backup".into()))
    );
}

#[cfg(feature = "migrations")]
#[test]
fn installer_preserves_the_runtime_storage_error() {
    use ccstorlib::persistence_kit::StorageError;
    use ccstorlib::persistence_kit_schema_migrations::SchemaMigrationError;

    let error: persistence_kit_schema_migrations::SchemaMigrationError =
        StorageError::StorageLayoutRequiresMigration {
            stored_version: 0,
            current_version: 1,
        }
        .into();
    assert_eq!(
        error,
        SchemaMigrationError::Storage(persistence_kit::StorageError::StorageLayoutRequiresMigration {
            stored_version: 0,
            current_version: 1,
        })
    );
}
