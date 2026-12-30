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
