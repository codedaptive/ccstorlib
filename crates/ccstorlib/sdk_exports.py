"""Locate the public declarations the consumer contract requires in moot-system Rust sources."""

_KIT = "packages/kits/PersistenceKit/rust/src"
_UPGRADE = "packages/kits/PersistenceKit/rust/schema-migrations/src"
_CIPHER = "packages/libs/EstateEncryption/rust/src"
_STORAGE = f"{_KIT}/storage.rs"


def _items(kind, *names):
    return {name: f"pub {kind} {name}" for name in names}


def _members(owner, *names):
    return {f"{owner}::{name}": name for name in names}


def _methods(owner, keyword, *names):
    return {f"{owner}::{name}": f"{keyword} {name}(" for name in names}


_REQUIRED = {
    (f"{_KIT}/storage/backend_configuration.rs", "pub enum BackendConfiguration"):
        _members("BackendConfiguration", "Sqlite"),
    (f"{_KIT}/storage/estate_configuration_constructors.rs", "impl EstateConfiguration"):
        _methods("EstateConfiguration", "pub fn", "new", "with_install_key_backup"),
    (f"{_KIT}/storage/estate_configuration.rs", "pub struct EstateConfiguration"):
        {"EstateConfiguration::encryption_config": "pub encryption_config:"},
    (f"{_KIT}/encryption/estate_encryption_config.rs", None): _items("struct", "EstateEncryptionConfig"),
    (f"{_KIT}/encryption/estate_encryption_config_off.rs", "impl EstateEncryptionConfig"):
        _methods("EstateEncryptionConfig", "pub fn", "off"),
    (f"{_KIT}/encryption/install_key_path_occupied.rs", None):
        {"install_key_path_occupied": "pub fn install_key_path_occupied("},
    (f"{_KIT}/sqlite/sqlite_storage_new.rs", "impl SqliteStorage"): _methods("SqliteStorage", "pub fn", "new"),
    (f"{_KIT}/sqlite/admission/sqlite_storage_admission.rs", "impl SqliteStorage"):
        _methods("SqliteStorage", "pub fn", "admit"),
    (f"{_KIT}/sqlite/admission/sqlite_storage_activation.rs", "impl SqliteStorage"):
        _methods("SqliteStorage", "pub fn", "activate"),
    (_STORAGE, "pub trait Storage"): _methods(
        "Storage", "fn", "open", "open_existing", "current_schema_version_for", "schema_ledger_version_for",
        "table_exists", "audit_table_exists", "has_no_tables", "row_store", "transaction", "perform_maintenance"),
    (f"{_KIT}/storage/isolation_level.rs", "pub enum IsolationLevel"): _members("IsolationLevel", "Serializable"),
    (f"{_KIT}/storage/schema_ledger_version.rs", "pub enum SchemaLedgerVersion"):
        _members("SchemaLedgerVersion", "Absent", "Version"),
    (f"{_KIT}/error/storage_error.rs", "pub enum StorageError"): _members(
        "StorageError", "BackendError", "FrozenSchemaRequiresMigration", "StorageLayoutRequiresMigration",
        "MigrationFailed", "NotAPersistenceKitStore"),
    (f"{_KIT}/error.rs", None): _items("type", "StorageResult"),
    (f"{_KIT}/types.rs", None): {"RowKey::nil": "pub type RowKey = uuid::Uuid;"},
    (f"{_KIT}/types/row_handle.rs", None): _items("struct", "RowHandle"),
    (f"{_KIT}/types/storage_row.rs", None): _items("struct", "StorageRow"),
    (f"{_KIT}/types/typed_value.rs", None): _items("enum", "TypedValue"),
    (f"{_KIT}/row_store.rs", None): _items("trait", "RowStore"),
    (f"{_KIT}/predicate/storage_predicate.rs", None): _items("enum", "StoragePredicate"),
    (f"{_KIT}/predicate/order_clause.rs", None): _items("struct", "OrderClause"),
    (f"{_KIT}/schema/schema_declaration.rs", None): _items("struct", "SchemaDeclaration"),
    (f"{_KIT}/schema/column_declaration.rs", None): _items("struct", "ColumnDeclaration"),
    (f"{_KIT}/schema/table_declaration.rs", None): _items("struct", "TableDeclaration"),
    (f"{_KIT}/schema/index_declaration.rs", None): _items("struct", "IndexDeclaration"),
    (f"{_KIT}/schema/migration.rs", None): _items("struct", "Migration"),
    (f"{_KIT}/schema/schema_operation.rs", None): _items("enum", "SchemaOperation"),
    (f"{_CIPHER}/detect_estate_file_state.rs", None):
        {"detect_estate_file_state": "pub fn detect_estate_file_state("},
    (f"{_CIPHER}/estate_file_state.rs", None): _items("enum", "EstateFileState"),
    (f"{_CIPHER}/install_key_backup.rs", "pub enum InstallKeyBackup"):
        _members("InstallKeyBackup", "Directory", "Registry"),
    (f"{_CIPHER}/platform_default_from_home_in_folder.rs", None):
        {"platform_default_from_home_in_folder": "pub fn platform_default_from_home_in_folder("},
    (f"{_CIPHER}/migration_error.rs", "pub enum MigrationError"):
        _members("MigrationError", "InstallKeyUnavailable"),
    (f"{_UPGRADE}/schema_migration_error.rs", "pub enum SchemaMigrationError"):
        _members("SchemaMigrationError", "Storage"),
    (f"{_UPGRADE}/schema_upgrade_admission.rs", None): _items("struct", "SchemaUpgradeAdmission"),
    (f"{_UPGRADE}/mint_schema_upgrade_admission.rs", None):
        {"mint_schema_upgrade_admission": "pub fn mint_schema_upgrade_admission("},
    (f"{_UPGRADE}/upgrade_storage_layout.rs", None): {"upgrade_storage_layout": "pub fn upgrade_storage_layout("},
    (f"{_UPGRADE}/migrate_schema.rs", None): {"migrate_schema": "pub fn migrate_schema("},
}


def _word(character):
    return character.isalnum() or character == "_"


def _starts(line, prefix):
    if not line.startswith(prefix):
        return False
    return not (_word(prefix[-1]) and _word(line[len(prefix):len(prefix) + 1]))


def _code_lines(text):
    commented = False
    for number, line in enumerate(text.splitlines(), 1):
        commented = commented or line.lstrip().startswith("/*")
        if not commented:
            yield number, line
        elif "*/" in line:
            commented = False


def _line(text, opener, declaration):
    inside, indent = opener is None, "" if opener is None else "    "
    for number, line in _code_lines(text):
        if inside and _starts(line, indent + declaration):
            return number
        if opener is not None:
            inside = _starts(line, opener) or (inside and not line.startswith("}"))
    return None


def sdk_exports(tree, read):
    """Return found and missing required declarations. No re-export, visibility path or compile check is made."""
    paths = [path for path in {path for path, _ in _REQUIRED} if path in tree]
    blobs = read([tree[path][1] for path in paths])
    texts = {path: blobs[tree[path][1]].decode() for path in paths}
    found, missing = [], []
    for (path, opener), declarations in _REQUIRED.items():
        for name, declaration in declarations.items():
            number = _line(texts.get(path, ""), opener, declaration)
            if number:
                found.append({"name": name, "location": f"{path}:{number}"})
            else:
                missing.append({"name": name, "searched": path})
    migrate = _line(texts.get(_STORAGE, ""), "pub trait Storage", "fn migrate(")
    return {"found": found, "missing": missing, "storage_migrate": f"{_STORAGE}:{migrate}" if migrate else None}
