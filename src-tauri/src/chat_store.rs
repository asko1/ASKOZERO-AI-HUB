//! Transactional SQLite persistence for chat history.
//!
//! The public Tauri shape remains `{ threads, activeId }` so the frontend can
//! migrate without changing its chat model. Unknown thread/message fields are
//! preserved in JSON payload columns for forward compatibility.

use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::path::Path;
use std::time::Duration;

const SCHEMA_VERSION: i64 = 1;

pub fn open_database(path: &Path) -> Result<Connection, String> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)
            .map_err(|error| format!("Не удалось создать папку базы истории чатов: {error}"))?;
    }
    let connection = Connection::open(path)
        .map_err(|error| format!("Не удалось открыть базу истории чатов: {error}"))?;
    connection.busy_timeout(Duration::from_secs(5))
        .map_err(|error| format!("Не удалось настроить ожидание блокировки SQLite: {error}"))?;
    connection.pragma_update(None, "foreign_keys", "ON")
        .map_err(|error| format!("Не удалось включить связи SQLite: {error}"))?;
    connection.pragma_update(None, "journal_mode", "WAL")
        .map_err(|error| format!("Не удалось включить журнал SQLite WAL: {error}"))?;
    connection.pragma_update(None, "synchronous", "FULL")
        .map_err(|error| format!("Не удалось настроить надёжность SQLite: {error}"))?;
    initialize_schema(&connection)?;
    Ok(connection)
}

fn initialize_schema(connection: &Connection) -> Result<(), String> {
    let version: i64 = connection.pragma_query_value(None, "user_version", |row| row.get(0))
        .map_err(|error| format!("Не удалось прочитать версию базы чатов: {error}"))?;
    if version > SCHEMA_VERSION {
        return Err(format!("База чатов создана более новой версией приложения (schema {version})."));
    }
    if version == 0 {
        connection.execute_batch(
            "BEGIN IMMEDIATE;
             CREATE TABLE IF NOT EXISTS chats (
               id TEXT PRIMARY KEY NOT NULL,
               sort_order INTEGER NOT NULL,
               title TEXT NOT NULL DEFAULT '',
               updated_at TEXT NOT NULL DEFAULT '',
               summary TEXT NOT NULL DEFAULT '',
               summarized_count INTEGER NOT NULL DEFAULT 0,
               metadata_json TEXT NOT NULL
             );
             CREATE TABLE IF NOT EXISTS messages (
               id TEXT PRIMARY KEY NOT NULL,
               chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
               sort_order INTEGER NOT NULL,
               role TEXT NOT NULL,
               created_at TEXT NOT NULL DEFAULT '',
               content TEXT NOT NULL DEFAULT '',
               payload_json TEXT NOT NULL
             );
             CREATE INDEX IF NOT EXISTS idx_messages_chat_order ON messages(chat_id, sort_order);
             CREATE TABLE IF NOT EXISTS app_metadata (
               key TEXT PRIMARY KEY NOT NULL,
               value TEXT NOT NULL
             );
             PRAGMA user_version = 1;
             COMMIT;"
        ).map_err(|error| format!("Не удалось создать схему базы чатов: {error}"))?;
    }
    Ok(())
}

pub fn legacy_import_completed(connection: &Connection) -> Result<bool, String> {
    let value = connection.query_row(
        "SELECT value FROM app_metadata WHERE key = 'legacy_json_imported'",
        [],
        |row| row.get::<_, String>(0),
    ).optional().map_err(|error| format!("Не удалось проверить миграцию истории чатов: {error}"))?;
    Ok(value.as_deref() == Some("1"))
}

pub fn mark_legacy_import_completed(connection: &mut Connection) -> Result<(), String> {
    let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(|error| format!("Не удалось начать фиксацию миграции истории чатов: {error}"))?;
    transaction.execute(
        "INSERT INTO app_metadata(key, value) VALUES('legacy_json_imported', '1')
         ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        [],
    ).map_err(|error| format!("Не удалось отметить миграцию истории чатов: {error}"))?;
    transaction.commit().map_err(|error| format!("Не удалось завершить миграцию истории чатов: {error}"))
}

pub fn save_history(connection: &mut Connection, history: &Value, max_bytes: usize) -> Result<(), String> {
    if !history.is_object() || !history.get("threads").is_some_and(Value::is_array) {
        return Err("Формат истории чатов должен содержать массив threads.".into());
    }
    let serialized_size = serde_json::to_vec(history)
        .map_err(|error| format!("Не удалось проверить размер истории чатов: {error}"))?.len();
    if serialized_size > max_bytes {
        return Err(format!("История чатов превышает безопасный лимит {max_bytes} байт."));
    }

    let threads = history.get("threads").and_then(Value::as_array).expect("validated above");
    let active_id = history.get("activeId").and_then(Value::as_str).unwrap_or_default();
    let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(|error| format!("Не удалось начать сохранение истории чатов: {error}"))?;
    transaction.execute("DELETE FROM chats", [])
        .map_err(|error| format!("Не удалось подготовить обновление истории чатов: {error}"))?;

    for (chat_order, thread) in threads.iter().enumerate() {
        let object = thread.as_object().ok_or_else(|| format!("Запись чата {} имеет неверный формат.", chat_order + 1))?;
        let id = object.get("id").and_then(Value::as_str).filter(|value| !value.trim().is_empty())
            .ok_or_else(|| format!("У записи чата {} отсутствует идентификатор.", chat_order + 1))?;
        let messages = object.get("messages").and_then(Value::as_array)
            .ok_or_else(|| format!("У чата {id} отсутствует список сообщений."))?;
        let title = object.get("title").and_then(Value::as_str).unwrap_or_default();
        let updated_at = object.get("updatedAt").and_then(Value::as_str).unwrap_or_default();
        let summary = object.get("summary").and_then(Value::as_str).unwrap_or_default();
        let summarized_count = object.get("summarizedCount").and_then(Value::as_i64).unwrap_or(0).max(0);
        let mut metadata = thread.clone();
        metadata.as_object_mut().expect("thread object validated").remove("messages");
        let metadata_json = serde_json::to_string(&metadata)
            .map_err(|error| format!("Не удалось сериализовать метаданные чата {id}: {error}"))?;
        transaction.execute(
            "INSERT INTO chats(id, sort_order, title, updated_at, summary, summarized_count, metadata_json)
             VALUES(?1, ?2, ?3, ?4, ?5, ?6, ?7)",
            params![id, chat_order as i64, title, updated_at, summary, summarized_count, metadata_json],
        ).map_err(|error| format!("Не удалось сохранить чат {id}: {error}"))?;

        for (message_order, message) in messages.iter().enumerate() {
            let message_object = message.as_object()
                .ok_or_else(|| format!("Сообщение {} чата {id} имеет неверный формат.", message_order + 1))?;
            let message_id = message_object.get("id").and_then(Value::as_str).filter(|value| !value.trim().is_empty())
                .ok_or_else(|| format!("У сообщения {} чата {id} отсутствует идентификатор.", message_order + 1))?;
            let role = message_object.get("role").and_then(Value::as_str).unwrap_or("unknown");
            let created_at = message_object.get("createdAt").and_then(Value::as_str).unwrap_or_default();
            let content = message_object.get("content").and_then(Value::as_str).unwrap_or_default();
            let payload_json = serde_json::to_string(message)
                .map_err(|error| format!("Не удалось сериализовать сообщение {message_id}: {error}"))?;
            transaction.execute(
                "INSERT INTO messages(id, chat_id, sort_order, role, created_at, content, payload_json)
                 VALUES(?1, ?2, ?3, ?4, ?5, ?6, ?7)",
                params![message_id, id, message_order as i64, role, created_at, content, payload_json],
            ).map_err(|error| format!("Не удалось сохранить сообщение {message_id}: {error}"))?;
        }
    }

    transaction.execute(
        "INSERT INTO app_metadata(key, value) VALUES('active_chat_id', ?1)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        [active_id],
    ).map_err(|error| format!("Не удалось сохранить выбранный чат: {error}"))?;
    transaction.commit().map_err(|error| format!("Не удалось зафиксировать историю чатов: {error}"))
}

pub fn load_history(connection: &Connection) -> Result<Value, String> {
    let mut statement = connection.prepare(
        "SELECT id, metadata_json FROM chats ORDER BY sort_order ASC, updated_at DESC"
    ).map_err(|error| format!("Не удалось подготовить чтение списка чатов: {error}"))?;
    let rows = statement.query_map([], |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?)))
        .map_err(|error| format!("Не удалось прочитать список чатов: {error}"))?;
    let chat_rows: Vec<(String, String)> = rows.collect::<Result<_, _>>()
        .map_err(|error| format!("Не удалось получить список чатов: {error}"))?;

    let mut threads = Vec::with_capacity(chat_rows.len());
    for (id, metadata_json) in chat_rows {
        let mut metadata: Value = serde_json::from_str(&metadata_json)
            .map_err(|error| format!("Метаданные чата {id} повреждены: {error}"))?;
        if !metadata.is_object() {
            return Err(format!("Метаданные чата {id} имеют неверный формат."));
        }
        let mut message_statement = connection.prepare(
            "SELECT payload_json FROM messages WHERE chat_id = ?1 ORDER BY sort_order ASC"
        ).map_err(|error| format!("Не удалось подготовить чтение сообщений чата {id}: {error}"))?;
        let message_rows = message_statement.query_map([&id], |row| row.get::<_, String>(0))
            .map_err(|error| format!("Не удалось прочитать сообщения чата {id}: {error}"))?;
        let mut messages = Vec::new();
        for row in message_rows {
            let payload = row.map_err(|error| format!("Не удалось получить сообщение чата {id}: {error}"))?;
            messages.push(serde_json::from_str::<Value>(&payload)
                .map_err(|error| format!("Сообщение чата {id} повреждено: {error}"))?);
        }
        metadata["id"] = Value::String(id);
        metadata["messages"] = Value::Array(messages);
        threads.push(metadata);
    }

    let active_id = connection.query_row(
        "SELECT value FROM app_metadata WHERE key = 'active_chat_id'",
        [],
        |row| row.get::<_, String>(0),
    ).optional().map_err(|error| format!("Не удалось прочитать выбранный чат: {error}"))?.unwrap_or_default();
    Ok(json!({"threads": threads, "activeId": active_id}))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn memory_database() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection.pragma_update(None, "foreign_keys", "ON").unwrap();
        initialize_schema(&connection).unwrap();
        connection
    }

    #[test]
    fn save_and_load_round_trip_preserves_unknown_thread_and_message_fields() {
        let mut connection = memory_database();
        let history = json!({
            "activeId": "chat-1",
            "threads": [{
                "id": "chat-1", "title": "Test", "updatedAt": "2026-12-22T00:00:00Z",
                "summary": "summary", "summarizedCount": 3, "futureThreadField": {"x": 1},
                "messages": [{"id": "m-1", "role": "user", "content": "Hello", "createdAt": "now", "futureMessageField": true}]
            }]
        });
        save_history(&mut connection, &history, 1024 * 1024).unwrap();
        let loaded = load_history(&connection).unwrap();
        assert_eq!(loaded, history);
    }

    #[test]
    fn invalid_history_does_not_replace_committed_data() {
        let mut connection = memory_database();
        let valid = json!({"activeId":"c1","threads":[{"id":"c1","messages":[]}]});
        save_history(&mut connection, &valid, 1024 * 1024).unwrap();
        let invalid = json!({"activeId":"c2","threads":[{"id":"c2","messages":[{"role":"user"}]}]});
        assert!(save_history(&mut connection, &invalid, 1024 * 1024).is_err());
        assert_eq!(load_history(&connection).unwrap(), valid);
    }

    #[test]
    fn transaction_rejects_oversized_history_before_mutating_database() {
        let mut connection = memory_database();
        let valid = json!({"activeId":"c1","threads":[{"id":"c1","messages":[]}]});
        save_history(&mut connection, &valid, 1024 * 1024).unwrap();
        assert!(save_history(&mut connection, &valid, 1).is_err());
        assert_eq!(load_history(&connection).unwrap(), valid);
    }

    #[test]
    fn legacy_migration_marker_is_transactional_and_idempotent() {
        let mut connection = memory_database();
        assert!(!legacy_import_completed(&connection).unwrap());
        mark_legacy_import_completed(&mut connection).unwrap();
        assert!(legacy_import_completed(&connection).unwrap());
        mark_legacy_import_completed(&mut connection).unwrap();
        assert!(legacy_import_completed(&connection).unwrap());
    }
}
