//! Internal, non-UI quality and integrity checks for ASKOZERO AI Hub.
//! Runtime checks are bounded and non-destructive; only the diagnostic report is written.
use serde::{Deserialize, Serialize};
use std::{io::Read, path::{Path, PathBuf}, time::{Instant, SystemTime, UNIX_EPOCH}};
use tauri::AppHandle;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QaCheck {
    pub id: String,
    pub category: String,
    pub status: String,
    pub severity: String,
    pub duration_ms: u64,
    pub message: String,
    pub remediation: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QaReport {
    pub schema_version: u32,
    pub app_version: String,
    pub generated_at_unix: u64,
    pub overall: String,
    pub passed: usize,
    pub failed: usize,
    pub skipped: usize,
    pub checks: Vec<QaCheck>,
    #[serde(default)]
    pub events: Vec<QaEvent>,
    #[serde(default)]
    pub event_count: usize,
}

/// Bounded runtime event describing an observed subsystem transition or failure.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QaEvent {
    pub id: String,
    pub source: String,
    pub category: String,
    pub severity: String,
    pub status: String,
    pub message: String,
    pub last_seen: String,
}

pub const EVENT_LIMIT: usize = 200;

/// Redact credentials before runtime messages are persisted in the diagnostic report.
/// Error strings can contain full URLs or authorization fragments from HTTP clients.
pub(crate) fn sanitize_diagnostic_message(message: &str) -> String {
    fn redact_assignments(value: &mut String) {
        const SENSITIVE_KEYS: &[&str] = &[
            "api_key", "api-key", "apikey", "access_token", "access-token", "accesstoken",
            "refresh_token", "refresh-token", "refreshtoken", "id_token", "id-token", "idtoken", "token",
            "authorization", "password", "passwd", "secret", "client_secret", "client-secret", "clientsecret",
            "client_id_secret", "signature", "x-api-key", "x_api_key", "xapikey",
            "cookie", "set-cookie", "set_cookie", "session_id", "session-id", "sessionid",
            "private_key", "private-key", "privatekey", "client-key", "client_key", "clientkey",
            "webhook_secret", "webhook-secret", "webhooksecret", "signing_key", "signing-key", "signingkey",
        ];
        for key in SENSITIVE_KEYS {
            let mut cursor = 0usize;
            loop {
                let lower = value.to_ascii_lowercase();
                let Some(relative) = lower.get(cursor..).and_then(|tail| tail.find(key)) else { break; };
                let start = cursor + relative;
                let end_key = start + key.len();
                let before_ok = start == 0 || !value.as_bytes()[start - 1].is_ascii_alphanumeric();
                let after_ok = end_key >= value.len() || !value.as_bytes()[end_key].is_ascii_alphanumeric();
                if !before_ok || !after_ok { cursor = end_key; continue; }
                let bytes = value.as_bytes();
                let mut value_start = end_key;
                while value_start < bytes.len() && bytes[value_start].is_ascii_whitespace() { value_start += 1; }
                if value_start >= bytes.len() || (bytes[value_start] != b'=' && bytes[value_start] != b':') {
                    cursor = end_key;
                    continue;
                }
                value_start += 1;
                while value_start < bytes.len() && bytes[value_start].is_ascii_whitespace() { value_start += 1; }
                let quote = bytes.get(value_start).copied().filter(|byte| *byte == b'"' || *byte == b'\'');
                if quote.is_some() { value_start += 1; }
                let mut value_end = value_start;
                while value_end < bytes.len() {
                    let byte = bytes[value_end];
                    if quote == Some(byte) { break; }
                    if quote.is_none() {
                        let assignment_delimiter = matches!(byte, b'&' | b'#' | b',' | b';' | b'}');
                        let authorization_delimiter = *key == "authorization" && matches!(byte, b'\n' | b'\r');
                        if assignment_delimiter || authorization_delimiter || (*key != "authorization" && byte.is_ascii_whitespace()) { break; }
                    }
                    value_end += 1;
                }
                if value_end > value_start {
                    value.replace_range(value_start..value_end, "[REDACTED]");
                    cursor = value_start + "[REDACTED]".len();
                } else {
                    cursor = (end_key + 1).min(value.len());
                }
            }
        }
    }

    let mut safe = message.chars().take(2000).collect::<String>();

    // Remove user-info embedded in URLs, such as https://user:password@host/.
    let mut cursor = 0usize;
    loop {
        let lower = safe.to_ascii_lowercase();
        let Some(relative) = lower.get(cursor..).and_then(|tail| tail.find("://")) else { break; };
        let authority_start = cursor + relative + 3;
        let authority_end = safe[authority_start..].find(|ch: char| ch.is_whitespace() || matches!(ch, '/' | '?' | '#'))
            .map(|offset| authority_start + offset).unwrap_or(safe.len());
        if let Some(at_offset) = safe[authority_start..authority_end].rfind('@') {
            let at = authority_start + at_offset;
            if at > authority_start {
                safe.replace_range(authority_start..at, "[REDACTED]");
                cursor = authority_start + "[REDACTED]".len() + 1;
                continue;
            }
        }
        cursor = authority_end;
        if cursor >= safe.len() { break; }
    }

    // Authorization headers may use a bearer token without an equals sign.
    let mut cursor = 0usize;
    loop {
        let lower = safe.to_ascii_lowercase();
        let Some(relative) = lower.get(cursor..).and_then(|tail| tail.find("bearer ")) else { break; };
        let token_start = cursor + relative + "bearer ".len();
        let token_end = safe[token_start..].find(|ch: char| ch.is_whitespace() || matches!(ch, ',' | ';' | '}' | '"' | '\''))
            .map(|offset| token_start + offset).unwrap_or(safe.len());
        if token_end > token_start {
            safe.replace_range(token_start..token_end, "[REDACTED]");
            cursor = token_start + "[REDACTED]".len();
        } else {
            break;
        }
    }

    redact_assignments(&mut safe);
    safe
}

pub async fn record_runtime_event(
    events: &tokio::sync::Mutex<Vec<QaEvent>>,
    source: &str, level: &str, status: &str, message: &str, timestamp: &str, id: &str,
) {
    let severity = match level.to_ascii_lowercase().as_str() {
        "error" | "critical" => "error",
        "warning" | "warn" => "warning",
        _ => "info",
    };
    let category = match source {
        "server" | "network" | "model_endpoint" | "model_generation" => "runtime",
        "voice" | "speech_to_text" | "text_to_speech" => "media",
        "training" => "training",
        "image" | "video" | "audio" | "image_generation" | "video_generation" | "audio_generation" => "generation",
        _ => "application",
    };
    let safe_message = sanitize_diagnostic_message(message);
    let mut buffer = events.lock().await;
    // Repeated polling often reports the same healthy state. Refresh that entry
    // instead of flooding the bounded journal with identical observations.
    if let Some(position) = buffer.iter().rposition(|event| {
        event.source == source && event.status == status && event.message == safe_message
    }) {
        let mut existing = buffer.remove(position);
        existing.severity = severity.to_string();
        existing.last_seen = timestamp.to_string();
        buffer.push(existing);
    } else {
        buffer.push(QaEvent {
            id: id.to_string(), source: source.to_string(), category: category.to_string(),
            severity: severity.to_string(), status: status.to_string(),
            message: safe_message, last_seen: timestamp.to_string(),
        });
    }
    if buffer.len() > EVENT_LIMIT { let excess = buffer.len() - EVENT_LIMIT; buffer.drain(0..excess); }
}

fn add_check(checks: &mut Vec<QaCheck>, id: &str, category: &str, result: Result<(), String>, severity: &str, remediation: Option<&str>, started: Instant) {
    let (status, message) = match result { Ok(()) => ("pass", "Проверка пройдена.".to_string()), Err(message) => ("fail", message) };
    checks.push(QaCheck { id: id.into(), category: category.into(), status: status.into(), severity: severity.into(), duration_ms: started.elapsed().as_millis().min(u64::MAX as u128) as u64, message, remediation: remediation.map(str::to_string) });
}

fn check_directory(path: &Path) -> Result<(), String> {
    if path.exists() && !path.is_dir() { return Err(format!("Путь существует, но не является каталогом: {}", path.display())); }
    if path.is_dir() { std::fs::read_dir(path).map_err(|e| format!("Каталог недоступен для чтения: {e}"))?; }
    Ok(())
}

pub(crate) const MAX_CONFIG_JSON_BYTES: usize = 32 * 1024 * 1024;
pub(crate) const MAX_CHAT_HISTORY_JSON_BYTES: usize = 128 * 1024 * 1024;
const MAX_QA_REPORT_BYTES: usize = 8 * 1024 * 1024;

pub(crate) fn read_file_bounded(path: &Path, max_bytes: usize) -> Result<Vec<u8>, String> {
    let file = std::fs::File::open(path).map_err(|e| format!("Файл существует, но не читается: {e}"))?;
    let mut bytes = Vec::with_capacity(max_bytes.min(64 * 1024));
    file.take(max_bytes as u64 + 1).read_to_end(&mut bytes)
        .map_err(|e| format!("Не удалось прочитать файл: {e}"))?;
    if bytes.len() > max_bytes {
        return Err(format!("Размер файла превышает безопасный лимит {} МиБ.", max_bytes / (1024 * 1024)));
    }
    Ok(bytes)
}

fn check_json_file(path: &Path, expected: &str) -> Result<(), String> {
    if !path.exists() { return Ok(()); }
    let max_bytes = if expected == "chat_history" { MAX_CHAT_HISTORY_JSON_BYTES } else { MAX_CONFIG_JSON_BYTES };
    let bytes = read_file_bounded(path, max_bytes)?;
    let value: serde_json::Value = serde_json::from_slice(&bytes).map_err(|e| format!("Некорректный JSON: {e}"))?;
    let valid_shape = match expected { "object" => value.is_object(), "chat_history" => value.is_object() && value.get("threads").is_some_and(serde_json::Value::is_array), _ => true };
    if !valid_shape { return Err(format!("JSON прочитан, но структура не соответствует формату {expected}.")); }
    Ok(())
}

fn report_path(app: &AppHandle) -> Result<PathBuf, String> {
    let dir = crate::app_data_dir(app).map_err(|e| format!("Не удалось определить каталог данных: {e}"))?;
    Ok(dir.join("diagnostics").join("qa_latest.json"))
}

pub fn run_startup_checks(app: &AppHandle) -> Result<QaReport, String> {
    let data_dir = crate::app_data_dir(app).map_err(|e| format!("Не удалось определить каталог данных: {e}"))?;
    let config_dir = data_dir.join("config");
    let config_file = config_dir.join("app_config.json");
    let backup_file = config_file.with_extension("json.bak");
    let diagnostics_dir = data_dir.join("diagnostics");
    let chats_dir = data_dir.join("chats");
    let chat_history = chats_dir.join("history.json");
    let mut checks = Vec::new();

    let started = Instant::now();
    add_check(&mut checks, "app_data_directory", "filesystem", std::fs::create_dir_all(&data_dir).map_err(|e| format!("Нет доступа к каталогу пользовательских данных: {e}")), "critical", Some("Проверьте права доступа и свободное место на диске, выбранном для ASKOZERO_DATA."), started);

    let started = Instant::now();
    add_check(&mut checks, "config_directory", "filesystem", check_directory(&config_dir), "high", Some("Проверьте, что config не занят файлом и доступен для чтения."), started);

    let started = Instant::now();
    add_check(&mut checks, "config_primary_json", "configuration", check_json_file(&config_file, "object"), "critical", Some("Восстановите конфигурацию из резервной копии; исходный файл автоматически не перезаписывается."), started);

    let started = Instant::now();
    add_check(&mut checks, "config_backup_json", "configuration", check_json_file(&backup_file, "object"), "medium", Some("Проверьте резервную копию; не удаляйте её до восстановления основной конфигурации."), started);

    let started = Instant::now();
    add_check(&mut checks, "chat_history", "user_data", check_json_file(&chat_history, "chat_history"), "high", Some("Проверьте резервную копию истории чатов."), started);

    let started = Instant::now();
    add_check(&mut checks, "diagnostics_directory", "filesystem", std::fs::create_dir_all(&diagnostics_dir).map_err(|e| format!("Не удалось подготовить каталог диагностики: {e}")), "high", Some("Проверьте права записи в каталог данных приложения."), started);

    let started = Instant::now();
    let executable_check = std::env::current_exe().map_err(|e| format!("Не удалось определить исполняемый файл: {e}"))
        .and_then(|path| std::fs::metadata(path).map_err(|e| format!("Не удалось прочитать сведения об исполняемом файле: {e}")))
        .and_then(|metadata| if metadata.is_file() { Ok(()) } else { Err("Путь приложения не является файлом.".into()) });
    add_check(&mut checks, "application_executable", "runtime", executable_check, "critical", Some("Проверьте целостность установки приложения."), started);

    let passed = checks.iter().filter(|c| c.status == "pass").count();
    let failed = checks.iter().filter(|c| c.status == "fail").count();
    let critical_failed = checks.iter().any(|c| c.status == "fail" && c.severity == "critical");
    let generated_at_unix = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
    let report = QaReport { schema_version: 2, app_version: env!("CARGO_PKG_VERSION").into(), generated_at_unix,
        overall: if critical_failed { "critical" } else if failed > 0 { "degraded" } else { "healthy" }.into(),
        passed, failed, skipped: 0, checks, events: Vec::new(), event_count: 0 };

    let path = report_path(app)?;
    let parent = path.parent().ok_or_else(|| "Неверный путь диагностического отчёта".to_string())?;
    std::fs::create_dir_all(parent).map_err(|e| format!("Не удалось создать каталог диагностики: {e}"))?;
    let bytes = serde_json::to_vec_pretty(&report).map_err(|e| format!("Не удалось сериализовать QA-отчёт: {e}"))?;
    let temp = path.with_extension("json.tmp");
    std::fs::write(&temp, bytes).map_err(|e| format!("Не удалось записать QA-отчёт: {e}"))?;
    std::fs::rename(&temp, &path).or_else(|_| { std::fs::copy(&temp, &path).map(|_| ())?; std::fs::remove_file(&temp) })
        .map_err(|e| format!("Не удалось сохранить QA-отчёт: {e}"))?;
    Ok(report)
}

pub fn latest_report(app: &AppHandle) -> Result<QaReport, String> {
    let path = report_path(app)?;
    if !path.is_file() { return run_startup_checks(app); }
    let bytes = read_file_bounded(&path, MAX_QA_REPORT_BYTES)
        .map_err(|e| format!("Не удалось безопасно прочитать QA-отчёт: {e}"))?;
    serde_json::from_slice(&bytes).map_err(|e| format!("QA-отчёт повреждён: {e}"))
}


pub fn attach_runtime_events(report: &mut QaReport, events: Vec<QaEvent>) {
    report.event_count = events.len();
    report.events = events;
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn json_validation_rejects_malformed_content() {
        let path = std::env::temp_dir().join(format!("az-qa-{}.json", std::process::id()));
        std::fs::write(&path, b"{broken").unwrap();
        assert!(check_json_file(&path, "object").is_err());
        let _ = std::fs::remove_file(path);
    }
    #[test]
    fn chat_history_requires_threads_array() {
        let path = std::env::temp_dir().join(format!("az-qa-chat-{}.json", std::process::id()));
        std::fs::write(&path, br#"{"threads":[]}"#).unwrap();
        assert!(check_json_file(&path, "chat_history").is_ok());
        std::fs::write(&path, br#"{"threads":{}}"#).unwrap();
        assert!(check_json_file(&path, "chat_history").is_err());
        let _ = std::fs::remove_file(path);
    }
    #[test]
    fn absent_optional_config_is_not_an_error() {
        let path = std::env::temp_dir().join(format!("az-qa-absent-{}.json", std::process::id()));
        let _ = std::fs::remove_file(&path);
        assert!(check_json_file(&path, "object").is_ok());
    }

    #[test]
    fn bounded_file_reader_accepts_exact_limit_and_rejects_oversized_input() {
        let path = std::env::temp_dir().join(format!("az-qa-large-{}.json", std::process::id()));
        std::fs::write(&path, vec![b'x'; 1024]).unwrap();
        assert_eq!(read_file_bounded(&path, 1024).unwrap().len(), 1024);
        std::fs::write(&path, vec![b' '; 1025]).unwrap();
        assert!(read_file_bounded(&path, 1024).is_err());
        let _ = std::fs::remove_file(path);
    }

    #[tokio::test]
    async fn runtime_event_registry_is_bounded_and_classifies_severity() {
        let events = tokio::sync::Mutex::new(Vec::new());
        for index in 0..(EVENT_LIMIT + 5) {
            record_runtime_event(&events, "server", if index == 0 { "error" } else { "info" }, &format!("running-{index}"), &format!("test event {index}"), "2026-12-17T00:00:00Z", &index.to_string()).await;
        }
        let buffer = events.lock().await;
        assert_eq!(buffer.len(), EVENT_LIMIT);
        assert_eq!(buffer.first().map(|event| event.id.as_str()), Some("5"));
        assert_eq!(buffer[0].category, "runtime");
        assert_eq!(buffer[0].severity, "info");
    }

    #[tokio::test]
    async fn runtime_events_assign_media_training_and_generation_categories() {
        let events = tokio::sync::Mutex::new(Vec::new());
        for (source, expected) in [("voice", "media"), ("training", "training"), ("image_generation", "generation"), ("video_generation", "generation"), ("audio_generation", "generation")] {
            record_runtime_event(&events, source, "info", "started", "event", "t", source).await;
            let buffer = events.lock().await;
            assert_eq!(buffer.last().map(|event| event.category.as_str()), Some(expected));
        }
    }

    #[tokio::test]
    async fn repeated_identical_runtime_observations_refresh_instead_of_flooding() {
        let events = tokio::sync::Mutex::new(Vec::new());
        record_runtime_event(&events, "model_endpoint", "info", "reachable", "API отвечает", "t1", "first").await;
        record_runtime_event(&events, "model_endpoint", "warning", "reachable", "API отвечает", "t2", "second").await;
        let buffer = events.lock().await;
        assert_eq!(buffer.len(), 1);
        assert_eq!(buffer[0].id, "first");
        assert_eq!(buffer[0].severity, "warning");
        assert_eq!(buffer[0].last_seen, "t2");
    }

    #[test]
    fn runtime_event_messages_redact_url_credentials_and_secret_parameters() {
        let value = sanitize_diagnostic_message(
            "request https://user:pass@example.test/v1?api_key=abc123&token=secret456 failed Authorization: Bearer bearer-secret",
        );
        assert!(!value.contains("user:pass"));
        assert!(!value.contains("abc123"));
        assert!(!value.contains("secret456"));
        assert!(!value.contains("bearer-secret"));
        assert!(value.contains("[REDACTED]"));
        let basic = sanitize_diagnostic_message("HTTP failure; Authorization: Basic dXNlcjpwYXNzd29yZA==, retry scheduled");
        assert!(!basic.contains("dXNlcjpwYXNzd29yZA=="));
        let cookie = sanitize_diagnostic_message("request failed; Cookie: session_id=private-session");
        assert!(!cookie.contains("private-session"));
    }

    #[test]
    fn diagnostic_redaction_covers_camel_case_and_extended_credential_names() {
        let value = sanitize_diagnostic_message(
            "clientSecret=client-value refreshToken=refresh-value id_token=id-value privateKey=private-value webhook-secret=hook-value",
        );
        for secret in ["client-value", "refresh-value", "id-value", "private-value", "hook-value"] {
            assert!(!value.contains(secret), "credential leaked: {secret}");
        }
        assert!(value.matches("[REDACTED]").count() >= 5);
    }

    #[test]
    fn runtime_event_message_redaction_preserves_safe_diagnostics_and_bounds_length() {
        let safe = sanitize_diagnostic_message("llama-server exited with status 1; log file: C:/ASKOZERO/server.log");
        assert!(safe.contains("llama-server exited with status 1"));
        assert!(safe.contains("server.log"));
        assert_eq!(sanitize_diagnostic_message(&"x".repeat(2500)).chars().count(), 2000);
    }

}
