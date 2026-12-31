use crate::{config::{ImageSettings, JournalEntry, TrainingSettings, VideoSettings}, state::{AppState, ProcessControl}, worker_protocol::{self, WorkerLifecycleStatus}};
#[cfg(windows)]
use crate::process_tree::ProcessTreeGuard;
use chrono::Utc;
use serde::Deserialize;
use serde_json::{json, Value};
use std::{io::{Read, Seek, SeekFrom}, path::{Path, PathBuf}, process::Stdio, sync::{Arc, atomic::{AtomicBool, AtomicU64, Ordering}}};
use tauri::{AppHandle, Emitter, Manager};
use tokio::{io::{AsyncBufReadExt, AsyncRead, AsyncReadExt, AsyncWriteExt, BufReader}, process::Command, sync::oneshot};
use uuid::Uuid;

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TrainingRequest {
    pub workspace_dir: String,
    pub python_executable: String,
    pub settings: TrainingSettings,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ImageGenerationRequest {
    pub workspace_dir: String,
    pub python_executable: String,
    pub prompt: String,
    pub mode: String,
    pub source_image: String,
    pub width: u32,
    pub height: u32,
    pub count: u32,
    pub strength: f64,
    pub seed: i64,
    pub style: String,
    pub settings: ImageSettings,
}

fn default_audio_task_type() -> String { "text2music".into() }
fn default_audio_format() -> String { "wav".into() }
fn default_audio_inference_steps() -> u32 { 8 }
fn default_audio_repainting_end() -> f64 { -1.0 }
fn default_audio_cover_strength() -> f64 { 1.0 }

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AudioGenerationRequest {
    pub workspace_dir: String,
    pub python_executable: String,
    pub prompt: String,
    pub duration: u32,
    pub settings: crate::config::AudioSettings,
    #[serde(default = "default_audio_task_type")]
    pub task_type: String,
    #[serde(default)]
    pub lyrics: String,
    #[serde(default)]
    pub source_audio_path: String,
    #[serde(default)]
    pub reference_audio_path: String,
    #[serde(default)]
    pub track_name: String,
    #[serde(default)]
    pub track_classes: Vec<String>,
    #[serde(default)]
    pub thinking: bool,
    #[serde(default)]
    pub bpm: u32,
    #[serde(default = "default_audio_inference_steps")]
    pub inference_steps: u32,
    #[serde(default)]
    pub repainting_start: f64,
    #[serde(default = "default_audio_repainting_end")]
    pub repainting_end: f64,
    #[serde(default = "default_audio_cover_strength")]
    pub cover_strength: f64,
    #[serde(default = "default_audio_format")]
    pub audio_format: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VideoGenerationRequest {
    pub workspace_dir: String,
    pub python_executable: String,
    pub prompt: String,
    pub mode: String,
    pub source_image: String,
    #[serde(default)]
    pub source_video: String,
    pub settings: VideoSettings,
}

#[derive(Debug, Clone, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TaskInfo {
    pub id: String,
    pub task_type: String,
    pub status: String,
    pub started_at: String,
    pub pid: Option<u32>,
    pub message: String,
    /// Additive localized-message contract for consumers that render task events.
    pub message_namespace: &'static str,
    pub message_version: u8,
    pub message_key: &'static str,
}

fn now() -> String { Utc::now().to_rfc3339() }

const SERVER_LOG_LINE_LIMIT: usize = 64 * 1024;
const SERVER_LOG_FILE_LIMIT_BYTES: u64 = 20 * 1024 * 1024;
const SERVER_LOG_BACKUP_LIMIT: usize = 3;

/// Produce a stable, filesystem-safe log filename from a profile ID. Profile IDs
/// are configuration data and must never be interpolated into a path verbatim.
/// The sanitized prefix is diagnostic only; the FNV-1a suffix keeps ordinary IDs
/// distinct without introducing a new runtime dependency.
fn llama_server_log_file_name(profile_id: &str) -> String {
    let prefix: String = profile_id.chars().take(40).map(|ch| {
        if ch.is_ascii_alphanumeric() || ch == '-' || ch == '_' { ch } else { '_' }
    }).collect();
    let prefix = if prefix.trim_matches('_').is_empty() { "profile" } else { &prefix };
    let mut hash = 0xcbf29ce484222325u64;
    for byte in profile_id.as_bytes() {
        hash ^= u64::from(*byte);
        hash = hash.wrapping_mul(0x100000001b3);
    }
    format!("llama-{prefix}-{hash:016x}.log")
}

/// Reserve space in the shared per-process log budget. Both stdout and stderr
/// use the same counter, so concurrent readers cannot exceed the file limit.
fn reserve_server_log_bytes(counter: &AtomicU64, bytes: u64) -> bool {
    counter.try_update(Ordering::AcqRel, Ordering::Acquire, |current| {
        current.checked_add(bytes).filter(|next| *next <= SERVER_LOG_FILE_LIMIT_BYTES)
    }).is_ok()
}

fn server_log_backup_path(path: &Path, index: usize) -> PathBuf {
    let mut name = path.as_os_str().to_os_string();
    name.push(format!(".{index}"));
    PathBuf::from(name)
}

/// Rotate only the selected llama log. Other diagnostics, task journals,
/// model files and user data are never enumerated for deletion.
fn rotate_server_log_if_needed(path: &Path) -> Result<(), String> {
    let size = match std::fs::metadata(path) {
        Ok(metadata) => metadata.len(),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(error) => return Err(format!("Не удалось проверить размер журнала llama.cpp: {error}")),
    };
    if size < SERVER_LOG_FILE_LIMIT_BYTES { return Ok(()); }

    let oldest = server_log_backup_path(path, SERVER_LOG_BACKUP_LIMIT);
    match std::fs::remove_file(&oldest) {
        Ok(()) => {},
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {},
        Err(error) => return Err(format!("Не удалось удалить старую ротацию журнала llama.cpp: {error}")),
    }
    for index in (1..SERVER_LOG_BACKUP_LIMIT).rev() {
        let source = server_log_backup_path(path, index);
        let destination = server_log_backup_path(path, index + 1);
        match std::fs::rename(&source, &destination) {
            Ok(()) => {},
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {},
            Err(error) => return Err(format!("Не удалось переместить ротацию журнала llama.cpp: {error}")),
        }
    }
    let first_backup = server_log_backup_path(path, 1);
    std::fs::rename(path, first_backup)
        .map_err(|error| format!("Не удалось ротировать журнал llama.cpp: {error}"))?;
    Ok(())
}

async fn write_bounded_server_log_record(
    log_file: &std::sync::Arc<tokio::sync::Mutex<tokio::fs::File>>,
    written_bytes: &std::sync::Arc<AtomicU64>,
    limit_notice_written: &std::sync::Arc<AtomicBool>,
    record: &str,
) -> bool {
    let bytes = record.len() as u64;
    if reserve_server_log_bytes(written_bytes, bytes) {
        let mut file = log_file.lock().await;
        return file.write_all(record.as_bytes()).await.is_ok();
    }
    if !limit_notice_written.swap(true, Ordering::AcqRel) {
        let notice = "[ASKOZERO] log file limit reached; further output omitted\n";
        if reserve_server_log_bytes(written_bytes, notice.len() as u64) {
            let mut file = log_file.lock().await;
            let _ = file.write_all(notice.as_bytes()).await;
        }
    }
    // Continue draining the child pipe even after the log budget is exhausted;
    // otherwise a verbose engine could block on a full stdout/stderr pipe.
    true
}

/// Copies a managed engine stream into its diagnostic log only after secret redaction.
/// Lines are bounded so a malformed/native process cannot allocate unbounded memory.
async fn drain_sanitized_server_stream<R>(
    mut stream: R,
    log_file: std::sync::Arc<tokio::sync::Mutex<tokio::fs::File>>,
    written_bytes: std::sync::Arc<AtomicU64>,
    limit_notice_written: std::sync::Arc<AtomicBool>,
    stream_name: &'static str,
) where R: AsyncRead + Unpin {
    let mut chunk = [0u8; 8192];
    let mut pending = Vec::with_capacity(4096);
    let mut dropping_oversized_line = false;
    loop {
        let count = match stream.read(&mut chunk).await {
            Ok(0) | Err(_) => break,
            Ok(count) => count,
        };
        for byte in &chunk[..count] {
            if *byte == b'\n' {
                let mut line = if dropping_oversized_line {
                    format!("[{stream_name}] [line truncated: exceeded 64 KiB]")
                } else {
                    String::from_utf8_lossy(&pending).trim_end_matches('\r').to_string()
                };
                if !line.is_empty() {
                    line = crate::qa_core::sanitize_diagnostic_message(&line);
                    let record = format!("[{stream_name}] {line}\n");
                    if !write_bounded_server_log_record(&log_file, &written_bytes, &limit_notice_written, &record).await { return; }
                }
                pending.clear();
                dropping_oversized_line = false;
            } else if !dropping_oversized_line {
                if pending.len() < SERVER_LOG_LINE_LIMIT {
                    pending.push(*byte);
                } else {
                    pending.clear();
                    dropping_oversized_line = true;
                }
            }
        }
    }
    if !pending.is_empty() || dropping_oversized_line {
        let line = if dropping_oversized_line {
            format!("[{stream_name}] [line truncated: exceeded 64 KiB]")
        } else {
            String::from_utf8_lossy(&pending).trim_end_matches('\r').to_string()
        };
        if !line.is_empty() {
            let safe = crate::qa_core::sanitize_diagnostic_message(&line);
            let record = format!("[{stream_name}] {safe}\n");
            let _ = write_bounded_server_log_record(&log_file, &written_bytes, &limit_notice_written, &record).await;
        }
    }
}


fn worker_script_candidates(
    manifest_dir: &Path,
    resource_dir: Option<&Path>,
    prefer_source: bool,
) -> Vec<PathBuf> {
    let source = manifest_dir.parent().unwrap_or(manifest_dir).join("python").join("az_worker.py");
    let resource = resource_dir.map(|dir| dir.join("python").join("az_worker.py"));
    let mut candidates = Vec::with_capacity(2);
    if prefer_source {
        candidates.push(source);
        if let Some(path) = resource { candidates.push(path); }
    } else {
        if let Some(path) = resource { candidates.push(path); }
        candidates.push(source);
    }
    candidates.dedup();
    candidates
}

pub fn worker_script(app: &AppHandle) -> Result<PathBuf, String> {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let resource_dir = app.path().resource_dir().ok();
    // In development, always prefer the repository's live Python sources. Tauri may
    // leave an older copy under target/debug/python after incremental builds; using
    // that stale copy caused patched Native Trainer code not to run. Release never
    // uses this script path and continues to use the bundled PyInstaller Worker.
    let candidates = worker_script_candidates(
        &manifest,
        resource_dir.as_deref(),
        cfg!(debug_assertions),
    );
    for candidate in &candidates {
        if candidate.is_file() { return Ok(candidate.clone()); }
    }
    let checked = candidates.iter().map(|path| format!("  - {}", path.display())).collect::<Vec<_>>().join("\n");
    Err(format!("Не найден Python worker. Проверены пути:\n{checked}"))
}

/// Return all supported locations for the bundled Release Worker.
///
/// On Windows Tauri's resource_dir() resolves to the directory containing the main
/// executable. NSIS installs each bundle.resources target directly below $INSTDIR,
/// so the canonical Worker path is `<exe-dir>\python-runtime\az_worker`. The
/// `resources/` variants remain read-only compatibility fallbacks for older manual
/// portable layouts; new Setup packages never use them. Never fall back to a system Python in Release.
fn release_worker_candidates(resource_dir: &Path, executable_dir: Option<&Path>) -> Vec<PathBuf> {
    let mut bases = vec![resource_dir.to_path_buf()];
    if let Some(parent) = resource_dir.parent() {
        bases.push(parent.to_path_buf());
    }
    if let Some(executable_dir) = executable_dir {
        bases.push(executable_dir.to_path_buf());
    }

    let layouts = [
        PathBuf::from("python-runtime").join("az_worker.exe"),
        PathBuf::from("python-runtime").join("az_worker").join("az_worker.exe"),
        PathBuf::from("resources").join("python-runtime").join("az_worker.exe"),
        PathBuf::from("resources").join("python-runtime").join("az_worker").join("az_worker.exe"),
    ];

    let mut candidates = Vec::new();
    for base in bases {
        for layout in &layouts {
            let candidate = base.join(layout);
            if !candidates.iter().any(|existing| existing == &candidate) {
                candidates.push(candidate);
            }
        }
    }
    candidates
}

/// Returns the executable and prefix arguments for the worker. Release builds
/// use the bundled PyInstaller runtime; source builds use the configured Python.
pub fn worker_command_parts(app: &AppHandle, python: &str) -> Result<(PathBuf, Vec<std::ffi::OsString>), String> {
    // Development builds must use the live Python source so that changes to
    // launch-config evaluator and worker handlers are picked up immediately. Release
    // builds use only the self-contained PyInstaller runtime.
    if !cfg!(debug_assertions) {
        let resource_dir = app.path().resource_dir()
            .map_err(|e| format!("Не удалось определить каталог ресурсов ASKOZERO: {e}"))?;
        let executable_dir = std::env::current_exe().ok()
            .and_then(|path| path.parent().map(Path::to_path_buf));
        let candidates = release_worker_candidates(&resource_dir, executable_dir.as_deref());
        if let Some(worker) = candidates.iter().find(|candidate| candidate.is_file()) {
            return Ok((worker.to_path_buf(), Vec::new()));
        }
        let checked_paths = candidates.iter()
            .map(|candidate| format!("  - {}", candidate.display()))
            .collect::<Vec<_>>()
            .join("\n");
        return Err(format!(
            "В release-пакете не найден автономный Python worker. Проверены пути:\n{}. Проверьте комплектность папки resources рядом с ASKOZERO.exe или пересоберите приложение через BUILD_RELEASE.bat. Системный Python в Release не используется.",
            checked_paths
        ));
    }
    let script = worker_script(app)?;
    let program = if python.trim().is_empty() { PathBuf::from("python") } else { PathBuf::from(python.trim()) };
    Ok((program, vec![script.into_os_string()]))
}


#[cfg(test)]
mod release_worker_candidate_tests {
    use super::{release_worker_candidates, worker_script_candidates};
    use std::path::{Path, PathBuf};

    #[test]
    fn development_worker_prefers_live_project_source_over_stale_resource_copy() {
        let manifest = Path::new("project/src-tauri");
        let resources = Path::new("project/src-tauri/target/debug");
        let candidates = worker_script_candidates(manifest, Some(resources), true);
        assert_eq!(candidates.first(), Some(&PathBuf::from("project/python/az_worker.py")));
        assert_eq!(candidates.get(1), Some(&PathBuf::from("project/src-tauri/target/debug/python/az_worker.py")));
    }

    #[test]
    fn non_development_worker_keeps_resource_copy_first() {
        let manifest = Path::new("project/src-tauri");
        let resources = Path::new("app/resources");
        let candidates = worker_script_candidates(manifest, Some(resources), false);
        assert_eq!(candidates.first(), Some(&PathBuf::from("app/resources/python/az_worker.py")));
    }

    #[test]
    fn candidate_search_supports_resource_dir_and_portable_resources_folder() {
        let root = PathBuf::from("app-root");
        let candidates = release_worker_candidates(&root, None);
        assert!(candidates.contains(&root.join("python-runtime").join("az_worker").join("az_worker.exe")));
        assert!(candidates.contains(&root.join("resources").join("python-runtime").join("az_worker").join("az_worker.exe")));
    }

    #[test]
    fn candidate_search_supports_tauri_resource_dir_and_executable_directory() {
        let root = PathBuf::from("app-root");
        let resources = root.join("resources");
        let candidates = release_worker_candidates(&resources, Some(&root));
        assert!(candidates.contains(&resources.join("python-runtime").join("az_worker").join("az_worker.exe")));
        assert!(candidates.contains(&root.join("resources").join("python-runtime").join("az_worker").join("az_worker.exe")));
    }
}

pub fn resolve_workspace(app: &AppHandle, configured: &str) -> Result<PathBuf, String> {
    if !configured.trim().is_empty() {
        let path = PathBuf::from(configured.trim()).expand_home();
        std::fs::create_dir_all(&path).map_err(|e| format!("Не удалось создать рабочую папку: {e}"))?;
        return Ok(path);
    }
    let data = crate::app_data_dir(app)?.join("workspace");
    std::fs::create_dir_all(&data).map_err(|e| format!("Не удалось создать рабочую папку: {e}"))?;
    Ok(data)
}

trait ExpandHome { fn expand_home(&self) -> PathBuf; }
impl ExpandHome for PathBuf {
    fn expand_home(&self) -> PathBuf {
        let raw = self.to_string_lossy();
        if raw == "~" || raw.starts_with("~/") || raw.starts_with("~\\") {
            if let Some(home) = dirs_home() {
                return home.join(raw.trim_start_matches("~/").trim_start_matches("~\\"));
            }
        }
        self.clone()
    }
}
fn dirs_home() -> Option<PathBuf> {
    std::env::var_os("USERPROFILE").or_else(|| std::env::var_os("HOME")).map(PathBuf::from)
}

static JOURNAL_FILE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
const JOURNAL_CACHE_LIMIT: usize = 800;
const JOURNAL_FILE_LIMIT_BYTES: u64 = 10 * 1024 * 1024;
const JOURNAL_BACKUP_LIMIT: usize = 5;

fn write_journal_file(app: &AppHandle, entry: &JournalEntry) -> Result<(), String> {
    let data_dir = crate::app_data_dir(app)
        .map_err(|error| format!("Не удалось определить папку журнала: {error}"))?;
    write_journal_entry_to_dir(&data_dir.join("logs"), entry, JOURNAL_FILE_LIMIT_BYTES)
}

fn write_journal_entry_to_dir(log_dir: &Path, entry: &JournalEntry, file_limit_bytes: u64) -> Result<(), String> {
    use std::io::Write;
    use std::time::{SystemTime, UNIX_EPOCH};

    // Serialize before touching the active file so a serialization failure
    // cannot rotate a healthy journal without appending the new record.
    let serialized = serde_json::to_string(entry)
        .map_err(|error| format!("Не удалось сериализовать запись журнала: {error}"))?;
    let _guard = JOURNAL_FILE_LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    std::fs::create_dir_all(log_dir)
        .map_err(|error| format!("Не удалось создать папку журнала: {error}"))?;
    let active = log_dir.join("processes.jsonl");

    let should_rotate = match std::fs::metadata(&active) {
        Ok(metadata) => metadata.len() >= file_limit_bytes,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
        Err(error) => return Err(format!("Не удалось проверить активный журнал: {error}")),
    };
    if should_rotate {
        let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_millis();
        let rotated = log_dir.join(format!("processes-{stamp}.jsonl"));
        std::fs::rename(&active, &rotated)
            .map_err(|error| format!("Не удалось ротировать журнал: {error}"))?;

        let mut backups = Vec::new();
        let entries = std::fs::read_dir(log_dir)
            .map_err(|error| format!("Не удалось перечислить резервные журналы: {error}"))?;
        for item in entries {
            let item = item.map_err(|error| format!("Не удалось прочитать запись каталога журналов: {error}"))?;
            let name = item.file_name();
            let name = name.to_string_lossy();
            if name.starts_with("processes-") && name.ends_with(".jsonl") {
                backups.push(item.path());
            }
        }
        backups.sort_by_key(|path: &std::path::PathBuf| {
            std::fs::metadata(path).and_then(|metadata| metadata.modified()).unwrap_or(UNIX_EPOCH)
        });
        while backups.len() > JOURNAL_BACKUP_LIMIT {
            let oldest = backups.remove(0);
            std::fs::remove_file(&oldest)
                .map_err(|error| format!("Не удалось удалить старый резервный журнал {}: {error}", oldest.display()))?;
        }
    }

    let mut file = std::fs::OpenOptions::new().create(true).append(true).open(&active)
        .map_err(|error| format!("Не удалось открыть журнал для записи: {error}"))?;
    writeln!(file, "{serialized}")
        .map_err(|error| format!("Не удалось записать строку журнала: {error}"))?;
    file.flush().map_err(|error| format!("Не удалось завершить запись журнала: {error}"))?;
    Ok(())
}

fn is_sensitive_payload_key(key: &str) -> bool {
    let normalized = key
        .chars()
        .filter(|ch| ch.is_ascii_alphanumeric())
        .flat_map(char::to_lowercase)
        .collect::<String>();
    matches!(normalized.as_str(),
        "apikey" | "xapikey" | "token" | "accesstoken" | "refreshtoken" |
        "authorization" | "password" | "passwd" | "secret" | "clientsecret" |
        "clientkey" | "privatekey" | "cookie" | "setcookie" | "sessionid" |
        "credential" | "credentials" | "webhooksecret" | "signingkey")
}

fn sanitize_worker_payload(value: &mut Value) {
    // Worker JSON is external input. Traverse it with an explicit heap-backed
    // worklist instead of recursive calls so deeply nested payloads cannot
    // consume the native thread stack. Credential values are replaced before
    // their children are queued, exactly as in the previous sanitizer.
    let mut pending: Vec<&mut Value> = vec![value];
    while let Some(current) = pending.pop() {
        match current {
            Value::String(message) => {
                *message = crate::qa_core::sanitize_diagnostic_message(message);
            }
            Value::Array(items) => {
                pending.extend(items.iter_mut());
            }
            Value::Object(fields) => {
                for (key, field) in fields.iter_mut() {
                    // JSON payloads often carry credentials as a plain value rather than
                    // embedding them in a URL/header string. Redact by key before walking
                    // nested structures so those values can never reach logs or the UI.
                    if is_sensitive_payload_key(key) {
                        *field = Value::String("[REDACTED]".into());
                    } else {
                        pending.push(field);
                    }
                }
            }
            _ => {}
        }
    }
}

async fn append_journal_to(
    app: &AppHandle,
    journal_cache: &std::sync::Arc<tokio::sync::Mutex<Vec<JournalEntry>>>,
    entry: &JournalEntry,
) {
    // Sanitize a copy only. Callers keep their original task result, while the
    // in-memory journal, persisted JSONL and frontend event share the same safe text.
    let mut safe_entry = entry.clone();
    safe_entry.message = crate::qa_core::sanitize_diagnostic_message(&entry.message);
    if safe_entry.error_code.is_none() && safe_entry.level == "error" {
        safe_entry.error_code = Some(crate::error::AppErrorCode::classify_message(&safe_entry.message).as_str().to_string());
    }

    // Cache and file updates are one serialized operation. Keeping the owned
    // cache guard in the blocking task prevents clear/refresh from interleaving,
    // without blocking an async runtime thread on file writes or log rotation.
    let cache_guard = journal_cache.clone().lock_owned().await;
    let app_for_write = app.clone();
    let entry_for_write = safe_entry.clone();
    let append_result = tokio::task::spawn_blocking(move || {
        let mut cache = cache_guard;
        // Persist first. A failed disk write must not create a success-looking
        // in-memory entry or emit an event that the journal cannot reload.
        write_journal_file(&app_for_write, &entry_for_write)?;
        cache.push(entry_for_write);
        if cache.len() > JOURNAL_CACHE_LIMIT {
            let remove = cache.len() - JOURNAL_CACHE_LIMIT;
            cache.drain(0..remove);
        }
        Ok::<(), String>(())
    }).await;
    match append_result {
        Ok(Ok(())) => { let _ = app.emit("az:journal-entry", &safe_entry); }
        Ok(Err(error)) => eprintln!("[Process Journal] append failed: {error}"),
        Err(error) => eprintln!("[Process Journal] background append failed: {error}"),
    }
}

async fn append_journal(app: &AppHandle, state: &AppState, entry: &JournalEntry) {
    append_journal_to(app, &state.journal_cache, entry).await;
}


fn native_journal_message_key(task_type: &str, status: &str) -> Option<&'static str> {
    match (task_type, status) {
        ("voice", "running") => Some("voiceTaskStarted"),
        ("voice", "completed") => Some("voiceTaskCompleted"),
        ("voice", "failed") => Some("voiceTaskFailed"),
        ("server", "running") => Some("serverStarted"),
        ("server", "stopped") => Some("serverStopped"),
        ("server", "pending") => Some("serverSettingsPending"),
        ("server", "failed") => Some("serverOperationFailed"),
        ("server", "oom_unloaded") => Some("managedServerOomUnloaded"),
        ("network", "catalog_available") => Some("serverCatalogAvailable"),
        ("network", "catalog_empty") => Some("serverCatalogEmpty"),
        ("network", "catalog_probe_failed") => Some("serverCatalogCheckFailed"),
        ("runtime", "generation_verified") => Some("runtimeGenerationVerified"),
        ("runtime", "generation_failed") => Some("runtimeGenerationFailed"),
        (_, "running") => Some("taskStarted"),
        (_, "completed") => Some("taskFinished"),
        (_, "stopped") | (_, "cancelled") => Some("taskCancelled"),
        (_, "failed") => Some("taskFailed"),
        _ => None,
    }
}

pub async fn record_event(
    app: &AppHandle,
    state: &AppState,
    task_type: &str,
    level: &str,
    status: &str,
    message: impl Into<String>,
) {
    let id = Uuid::new_v4().to_string();
    let timestamp = now();
    let message = message.into();
    crate::qa_core::record_runtime_event(&state.qa_events, task_type, level, status, &message, &timestamp, &id).await;
    append_journal(app, state, &JournalEntry {
        id, timestamp, task_id: format!("event-{}", Uuid::new_v4().simple()),
        task_type: task_type.to_string(), level: level.to_string(), status: status.to_string(),
        error_code: if level == "error" { Some(crate::error::AppErrorCode::classify_message(&message).as_str().to_string()) } else { None },
        message, message_key: native_journal_message_key(task_type, status).map(str::to_string), message_value_a: None, message_value_b: None, progress: None,
    }).await;
}

/// Watches an ASKOZERO-managed llama-server after its API becomes available.
/// The user-managed/external server path never starts this watcher.
fn watch_managed_llama_server(
    app: AppHandle,
    managed_servers: std::sync::Arc<tokio::sync::Mutex<std::collections::HashMap<String, tokio::process::Child>>>,
    watched_servers: std::sync::Arc<tokio::sync::Mutex<std::collections::HashSet<String>>>,
    journal_cache: std::sync::Arc<tokio::sync::Mutex<Vec<JournalEntry>>>,
    qa_events: std::sync::Arc<tokio::sync::Mutex<Vec<crate::qa_core::QaEvent>>>,
    profile_id: String,
    profile_name: String,
    log_path: PathBuf,
) {
    tokio::spawn(async move {
        loop {
            tokio::time::sleep(std::time::Duration::from_secs(2)).await;
            let outcome = {
                let mut managed = managed_servers.lock().await;
                let wait_result = managed.get_mut(&profile_id).map(|child| child.try_wait());
                match wait_result {
                    None | Some(Ok(None)) => None,
                    Some(Ok(Some(status))) => {
                        managed.remove(&profile_id);
                        Some(Ok((status.success(), status.to_string())))
                    }
                    Some(Err(error)) => {
                        managed.remove(&profile_id);
                        Some(Err(error.to_string()))
                    }
                }
            };
            if outcome.is_none() {
                // A restart replaces the Child stored under the same profile ID.
                // Recheck while holding the process-map lock so an old watcher
                // cannot unregister a newly launched server during that hand-off.
                let managed = managed_servers.lock().await;
                if managed.contains_key(&profile_id) {
                    continue;
                }
                let mut watched = watched_servers.lock().await;
                if !managed.contains_key(&profile_id) {
                    watched.remove(&profile_id);
                }
                break;
            }
            if let Some(result) = outcome {
                watched_servers.lock().await.remove(&profile_id);
                let (level, status, message, message_key) = match result {
                    Ok((successful_exit, exit_status)) => {
                        if successful_exit {
                            ("warning", "stopped", format!("Управляемый llama-server профиля «{profile_name}» завершился неожиданно с кодом успеха: {exit_status}. Журнал: {}", log_path.display()), "managedServerStopped")
                        } else {
                            ("error", "failed", format!("Управляемый llama-server профиля «{profile_name}» аварийно завершился: {exit_status}. Журнал: {}", log_path.display()), "managedServerStopped")
                        }
                    }
                    Err(error) => ("error", "failed", format!("Не удалось проверить процесс llama-server профиля «{profile_name}»: {error}. Журнал: {}", log_path.display()), "serverMonitorFailed"),
                };
                let entry = JournalEntry {
                    id: Uuid::new_v4().to_string(),
                    timestamp: now(),
                    task_id: format!("server-{}", Uuid::new_v4().simple()),
                    task_type: "server".into(),
                    level: level.into(),
                    status: status.into(),
                    error_code: if level == "error" { Some(crate::error::AppErrorCode::classify_message(&message).as_str().to_string()) } else { None },
                    message,
                    message_key: Some(message_key.to_string()), message_value_a: None, message_value_b: None,
                    progress: None,
                };
                append_journal_to(&app, &journal_cache, &entry).await;
                crate::qa_core::record_runtime_event(
                    &qa_events, "server", level, status, &entry.message,
                    &entry.timestamp, &entry.id,
                ).await;
                let _ = app.emit("az:server-exited", entry);
                break;
            }
        }
    });
}

fn supported_worker_message_key(key: &str) -> bool {
    matches!(key,
        "preparingFrame" | "generatingFrame" | "uploadingImage" | "uploadingVideo" | "uploadingAudio" |
        "submittingVideoWorkflow" | "videoWorkflowRunning" | "submittingAudioWorkflow" |
        "trainingProgress" | "trainingStep" | "trainingEpoch" | "trainingScriptStarted" | "trainingNativeEngineLaunching" |
        "taskStarted" | "taskFinished" | "taskCancelled" | "taskFailed" | "managedServerStopped" | "managedServerOomUnloaded" | "serverMonitorFailed" | "workerOutputReadFailed" |
        "voiceTaskStarted" | "voiceTaskCompleted" | "voiceTaskFailed" | "serverStarted" | "serverStopped" | "serverCatalogAvailable" | "serverCatalogEmpty" |
        "serverCatalogCheckFailed" | "serverOperationFailed" | "serverSettingsPending" | "runtimeGenerationVerified" | "runtimeGenerationFailed" |
        "frameCreated" | "partialFrameBatch" | "noFramesCreated" | "videoTaskQueued" | "audioTaskQueued" | "diagnosticFileCleanupFailed" |
        "imageVramFallback" | "imageVramFallbackSuccess"
    )
}

fn sanitize_loaded_journal_entry(mut entry: JournalEntry) -> JournalEntry {
    // Older releases may have persisted unsanitized diagnostic text. Sanitize on
    // read as well as write so historical records cannot re-expose credentials.
    entry.message = crate::qa_core::sanitize_diagnostic_message(&entry.message);
    if entry.error_code.is_none() && entry.level == "error" {
        entry.error_code = Some(crate::error::AppErrorCode::classify_message(&entry.message).as_str().to_string());
    }
    let valid_message_key = entry.message_key.as_deref().map(supported_worker_message_key).unwrap_or(false);
    if !valid_message_key {
        entry.message_key = None;
        entry.message_value_a = None;
        entry.message_value_b = None;
    } else {
        entry.message_value_a = entry.message_value_a.filter(|value| *value <= 1_000_000);
        entry.message_value_b = entry.message_value_b.filter(|value| *value <= 1_000_000);
    }
    entry
}

const JOURNAL_READ_FILE_LIMIT_BYTES: u64 = 10 * 1024 * 1024;

/// Read the newest bounded tail of a journal file. Older oversized logs from
/// pre-limit releases remain untouched on disk; only their newest records are loaded.
fn read_journal_tail(path: &Path) -> Option<String> {
    let path_metadata = std::fs::symlink_metadata(path).ok()?;
    if path_metadata.file_type().is_symlink() || !path_metadata.is_file() { return None; }
    let mut file = std::fs::File::open(path).ok()?;
    let file_size = file.metadata().ok()?.len();
    let offset = file_size.saturating_sub(JOURNAL_READ_FILE_LIMIT_BYTES);
    let starts_at_record_boundary = if offset == 0 {
        true
    } else {
        file.seek(SeekFrom::Start(offset - 1)).ok()?;
        let mut previous_byte = [0u8; 1];
        file.read_exact(&mut previous_byte).ok()?;
        previous_byte[0] == b'\n'
    };
    file.seek(SeekFrom::Start(offset)).ok()?;
    let mut bytes = Vec::with_capacity(file_size.min(JOURNAL_READ_FILE_LIMIT_BYTES) as usize);
    file.take(JOURNAL_READ_FILE_LIMIT_BYTES).read_to_end(&mut bytes).ok()?;
    if !starts_at_record_boundary {
        // Drop only the first partial record introduced by starting mid-line.
        let Some(newline) = bytes.iter().position(|byte| *byte == b'\n') else {
            return Some(String::new());
        };
        bytes.drain(..=newline);
    }
    Some(String::from_utf8_lossy(&bytes).into_owned())
}

pub fn load_journal(app: &AppHandle) -> Vec<JournalEntry> {
    // The async caller owns the journal cache mutex across this read. Appends
    // and clears acquire that same cache lock before touching the files.
    let Ok(data_dir) = crate::app_data_dir(app) else { return Vec::new(); };
    let log_dir = data_dir.join("logs");
    let Ok(entries) = std::fs::read_dir(&log_dir) else { return Vec::new(); };
    let mut paths: Vec<_> = entries.filter_map(Result::ok).map(|item| item.path())
        .filter(|path| path.file_name().and_then(|name| name.to_str()).map(|name| {
            name == "processes.jsonl" || (name.starts_with("processes-") && name.ends_with(".jsonl"))
        }).unwrap_or(false)).collect();
    paths.sort_by_key(|path| std::fs::metadata(path).and_then(|meta| meta.modified()).ok());
    // Current rotation keeps one active file and at most five backups. Ignore
    // stray legacy files beyond this window, preferring the newest timestamps.
    let max_files = JOURNAL_BACKUP_LIMIT + 1;
    let excess_files = paths.len().saturating_sub(max_files);
    if excess_files > 0 { paths.drain(0..excess_files); }
    // Keep only the most recent records while parsing. Extending an unbounded
    // Vec with every valid line first could transiently allocate hundreds of
    // thousands of JournalEntry objects before truncation to the UI limit.
    let mut records = std::collections::VecDeque::with_capacity(500);
    for path in paths {
        if let Some(content) = read_journal_tail(&path) {
            for line in content.lines() {
                let Ok(entry) = serde_json::from_str::<JournalEntry>(line) else { continue; };
                if records.len() == 500 { records.pop_front(); }
                records.push_back(sanitize_loaded_journal_entry(entry));
            }
        }
    }
    records.into_iter().collect()
}

#[cfg(test)]
mod bounded_journal_read_tests {
    use super::{read_journal_tail, JOURNAL_READ_FILE_LIMIT_BYTES};
    use std::io::Write;
    use uuid::Uuid;

    #[test]
    fn oversized_journal_keeps_a_record_when_tail_starts_on_a_line_boundary() {
        let root = std::env::temp_dir().join(format!("askozero-journal-boundary-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("processes.jsonl");
        let mut file = std::fs::File::create(&path).unwrap();
        file.write_all(b"old-record\n").unwrap();
        let tail = format!("latest-record\n{}", "x".repeat(JOURNAL_READ_FILE_LIMIT_BYTES as usize - 14));
        file.write_all(tail.as_bytes()).unwrap();
        drop(file);
        let value = read_journal_tail(&path).unwrap();
        assert!(value.starts_with("latest-record\n"));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn oversized_legacy_journal_loads_only_complete_recent_tail_records() {
        let root = std::env::temp_dir().join(format!("askozero-journal-tail-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("processes.jsonl");
        let mut file = std::fs::File::create(&path).unwrap();
        file.write_all(&vec![b'x'; JOURNAL_READ_FILE_LIMIT_BYTES as usize + 100]).unwrap();
        file.write_all(b"\nlatest-record\n").unwrap();
        drop(file);
        let tail = read_journal_tail(&path).unwrap();
        assert!(tail.contains("latest-record"));
        assert!(!tail.starts_with('x'));
        assert!(tail.len() <= JOURNAL_READ_FILE_LIMIT_BYTES as usize);
        std::fs::remove_dir_all(root).unwrap();
    }
}

#[cfg(test)]
mod journal_write_tests {
    use super::write_journal_entry_to_dir;
    use crate::config::JournalEntry;
    use std::fs;
    use uuid::Uuid;

    fn entry(id: &str) -> JournalEntry {
        JournalEntry {
            id: id.into(), timestamp: "2026-12-18T12:00:00Z".into(), task_id: "task-test".into(),
            task_type: "diagnostic".into(), level: "info".into(), status: "completed".into(),
            message: "journal test".into(), error_code: None, message_key: None,
            message_value_a: None, message_value_b: None, progress: Some(1.0),
        }
    }

    #[test]
    fn journal_writer_creates_directory_and_appends_valid_jsonl() {
        let root = std::env::temp_dir().join(format!("askozero-journal-write-{}", Uuid::new_v4().simple()));
        let log_dir = root.join("logs");
        write_journal_entry_to_dir(&log_dir, &entry("one"), 1024).unwrap();
        write_journal_entry_to_dir(&log_dir, &entry("two"), 1024).unwrap();
        let contents = fs::read_to_string(log_dir.join("processes.jsonl")).unwrap();
        let rows: Vec<JournalEntry> = contents.lines().map(|line| serde_json::from_str(line).unwrap()).collect();
        assert_eq!(rows.iter().map(|row| row.id.as_str()).collect::<Vec<_>>(), vec!["one", "two"]);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn journal_writer_propagates_directory_creation_errors() {
        let root = std::env::temp_dir().join(format!("askozero-journal-write-error-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&root).unwrap();
        let blocker = root.join("not-a-directory");
        fs::write(&blocker, b"preserve me").unwrap();
        assert!(write_journal_entry_to_dir(&blocker.join("logs"), &entry("must-not-commit"), 1024).is_err());
        assert_eq!(fs::read(&blocker).unwrap(), b"preserve me");
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn journal_rotation_prunes_backups_and_keeps_the_previous_active_log() {
        let root = std::env::temp_dir().join(format!("askozero-journal-rotation-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&root).unwrap();
        for index in 0..6 {
            fs::write(root.join(format!("processes-old-{index}.jsonl")), format!("backup-{index}")).unwrap();
        }
        std::thread::sleep(std::time::Duration::from_millis(20));
        fs::write(root.join("processes.jsonl"), b"previous active data").unwrap();
        write_journal_entry_to_dir(&root, &entry("new"), 1).unwrap();
        let names: Vec<_> = fs::read_dir(&root).unwrap().filter_map(Result::ok).map(|item| item.file_name().to_string_lossy().to_string()).collect();
        let backups: Vec<_> = names.iter().filter(|name| name.starts_with("processes-") && name.ends_with(".jsonl")).collect();
        assert_eq!(backups.len(), super::JOURNAL_BACKUP_LIMIT);
        let previous_is_preserved = backups.iter().any(|name| fs::read_to_string(root.join(name)).map(|value| value == "previous active data").unwrap_or(false));
        assert!(previous_is_preserved);
        let active = fs::read_to_string(root.join("processes.jsonl")).unwrap();
        assert_eq!(serde_json::from_str::<JournalEntry>(active.trim()).unwrap().id, "new");
        fs::remove_dir_all(root).unwrap();
    }
}

fn worker_message_metadata(value: &serde_json::Value) -> (Option<String>, Option<u64>, Option<u64>) {
    if value.get("messageNamespace").and_then(serde_json::Value::as_str) != Some("askozero.worker-message")
        || value.get("messageVersion").and_then(serde_json::Value::as_u64) != Some(1)
    {
        return (None, None, None);
    }
    let Some(key) = value.get("messageKey").and_then(serde_json::Value::as_str) else {
        return (None, None, None);
    };
    if !supported_worker_message_key(key) { return (None, None, None); }
    let bounded = |name: &str| value.get(name).and_then(serde_json::Value::as_u64).filter(|number| *number <= 1_000_000);
    (Some(key.to_string()), bounded("messageValueA"), bounded("messageValueB"))
}

fn emit_worker_status(
    app: &AppHandle,
    task_id: &str,
    task_type: &str,
    request_id: &str,
    status: WorkerLifecycleStatus,
    pid: Option<u32>,
    worker_id: Option<&str>,
    error_code: Option<&str>,
    diagnostic: Option<&str>,
) {
    let safe_diagnostic = diagnostic.map(crate::qa_core::sanitize_diagnostic_message)
        .map(|value| value.chars().take(600).collect::<String>());
    let _ = app.emit("az:worker-status", json!({
        "eventNamespace": "askozero.worker-lifecycle",
        "eventVersion": 1,
        "taskId": task_id,
        "taskType": task_type,
        "requestId": request_id,
        "status": status.as_str(),
        "pid": pid,
        "workerId": worker_id,
        "errorCode": error_code,
        "diagnostic": safe_diagnostic,
    }));
}

pub async fn start_worker_task(
    app: AppHandle,
    state: &AppState,
    task_type: &str,
    python: &str,
    args: Vec<String>,
    working_dir: PathBuf,
) -> Result<String, String> {
    start_worker_task_with_gpu_guard(app, state, task_type, python, args, working_dir, None).await
}

/// Start a locally hosted workflow task under the shared local-GPU coordinator.
/// Remote workflow endpoints deliberately bypass this gate because their compute
/// and memory are owned by the remote server, not by the user's machine.
async fn start_local_gpu_workflow_task(
    app: AppHandle,
    state: &AppState,
    task_type: &str,
    python: &str,
    args: Vec<String>,
    working_dir: PathBuf,
) -> Result<String, String> {
    let gpu_guard = state.gpu_runtime_gate.clone().lock_owned().await;
    let config = state.config.read().await.clone();
    if let Err(error) = suspend_managed_gpu_servers_for_media(&app, state, &config.profiles).await {
        return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, &error));
    }
    start_worker_task_with_gpu_guard(app, state, task_type, python, args, working_dir, Some(gpu_guard)).await
}

async fn start_worker_task_with_gpu_guard(
    app: AppHandle,
    state: &AppState,
    task_type: &str,
    python: &str,
    args: Vec<String>,
    working_dir: PathBuf,
    gpu_guard: Option<tokio::sync::OwnedMutexGuard<()>>,
) -> Result<String, String> {
    let task_id = Uuid::new_v4().simple().to_string();
    emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Starting, None, None, None, None);
    let (program, prefix_args) = match worker_command_parts(&app, python) {
        Ok(parts) => parts,
        Err(error) => {
            let code = crate::error::AppErrorCode::classify_message(&error);
            emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, None, None, Some(code.as_str()), Some(&error));
            return Err(crate::error::command_error_with_detail(code, &error));
        }
    };
    let mut command = Command::new(program);
    command.args(prefix_args).args(args).current_dir(working_dir)
        .env("ASKOZERO_REQUEST_ID", &task_id)
        .env("ASKOZERO_WORKER_START_GATE", "1")
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(error) => {
            let message = format!("Не удалось запустить Python worker для задачи {task_type}: {error}");
            let code = crate::error::AppErrorCode::classify_message(&message);
            emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, None, None, Some(code.as_str()), Some(&message));
            record_event(&app, state, task_type, "error", "failed", message.clone()).await;
            return Err(crate::error::command_error_with_detail(code, &message));
        }
    };
    let pid = child.id();
    // Own the entire Worker process tree, not only the direct Python PID. When
    // Python launches sd-cli.exe, descendants inherit Job Object membership.
    // Closing the final Job handle also kills any engine process that outlives
    // its Worker, including when ASKOZERO exits unexpectedly.
    #[cfg(windows)]
    let process_tree = {
        let worker_pid = match pid {
            Some(worker_pid) => worker_pid,
            None => {
                let _ = child.kill().await;
                let _ = child.wait().await;
                let detail = "Windows did not provide a PID for the Worker; refusing to start an unmanaged image engine.";
                emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, None, None, Some("process_failed"), Some(detail));
                return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, detail));
            }
        };
        match ProcessTreeGuard::attach(worker_pid) {
            Ok(job) => Some(std::sync::Arc::new(job)),
            Err(error) => {
                let _ = child.kill().await;
                let _ = child.wait().await;
                let detail = format!("ASKOZERO refused to start {task_type}: Windows could not attach Worker PID {worker_pid} to a kill-on-close Job Object ({error}). No unmanaged sd-cli process was started.");
                eprintln!("[ASKOZERO][PROCESS_TREE][FATAL] {detail}");
                emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, Some(worker_pid), None, Some("process_failed"), Some(&detail));
                record_event(&app, state, task_type, "error", "failed", detail.clone()).await;
                return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, &detail));
            }
        }
    };
    // The Worker blocks on stdin until Rust has assigned it to the Job Object.
    // This closes the race where Python could spawn sd-cli.exe before the
    // parent process was attached (existing descendants are not retroactively
    // added to a Job Object).
    let mut startup_gate = match child.stdin.take() {
        Some(stdin) => stdin,
        None => {
            #[cfg(windows)]
            if let Some(job) = process_tree.as_ref() { let _ = job.terminate(); }
            let _ = child.kill().await;
            return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, "Worker startup gate stdin was not available."));
        }
    };
    if let Err(error) = startup_gate.write_all(b"ASKOZERO_START\n").await {
        #[cfg(windows)]
        if let Some(job) = process_tree.as_ref() { let _ = job.terminate(); }
        let _ = child.kill().await;
        let message = format!("Unable to release Worker startup gate: {error}");
        return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, &message));
    }
    let _ = startup_gate.shutdown().await;
    drop(startup_gate);

    let stdout = match child.stdout.take() {
        Some(stream) => stream,
        None => {
            let _ = child.kill().await;
            emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, pid, None, Some("process_failed"), Some("Worker did not provide stdout."));
            return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, "Worker did not provide stdout."));
        }
    };
    let stderr = match child.stderr.take() {
        Some(stream) => stream,
        None => {
            let _ = child.kill().await;
            emit_worker_status(&app, &task_id, task_type, &task_id, WorkerLifecycleStatus::Error, pid, None, Some("process_failed"), Some("Worker did not provide stderr."));
            return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, "Worker did not provide stderr."));
        }
    };
    let (cancel_tx, mut cancel_rx) = oneshot::channel();
    {
        let mut tasks = state.cancel_tokens.lock().await;
        #[cfg(windows)]
        tasks.insert(task_id.clone(), ProcessControl { cancel: cancel_tx, pid, process_tree: process_tree.clone() });
        #[cfg(not(windows))]
        tasks.insert(task_id.clone(), ProcessControl { cancel: cancel_tx, pid });
    }

    let started = now();
    append_journal(&app, state, &JournalEntry {
        id: Uuid::new_v4().to_string(), timestamp: started.clone(), task_id: task_id.clone(),
        task_type: task_type.to_string(), level: "info".into(), status: "running".into(),
        message: format!("Запущена задача {} (PID {})", task_type, pid.map(|v| v.to_string()).unwrap_or_else(|| "?".into())), error_code: None,
        message_key: Some("taskStarted".into()), message_value_a: None, message_value_b: None, progress: Some(0.0),
    }).await;
    let _ = app.emit("az:task-started", TaskInfo { id: task_id.clone(), task_type: task_type.to_string(), status: "running".into(), started_at: started, pid, message: "Задача запущена".into(), message_namespace: "askozero.worker-message", message_version: 1, message_key: "taskStarted" });

    let app_monitor = app.clone();
    let task_id_monitor = task_id.clone();
    let task_type_monitor = task_type.to_string();
    let journal_cache = state.journal_cache.clone();
    let cancel_map = state.cancel_tokens.clone();
    #[cfg(windows)]
    let worker_process_tree = process_tree.clone();

    // Drain stderr concurrently so native engine warnings cannot fill the pipe
    // and deadlock a worker. Only actionable warnings/errors enter the journal.
    let app_stderr = app.clone();
    let task_id_stderr = task_id.clone();
    let task_type_stderr = task_type.to_string();
    let journal_cache_stderr = state.journal_cache.clone();
    tokio::spawn(async move {
        let mut stderr_lines = BufReader::new(stderr).lines();
        while let Ok(Some(line)) = stderr_lines.next_line().await {
            let line = crate::qa_core::sanitize_diagnostic_message(&line);
            let lower = line.to_lowercase();
            let is_error = ["error", "exception", "traceback", "failed", "fatal"].iter().any(|needle| lower.contains(needle));
            let is_warning = is_error || lower.contains("warning") || lower.contains("warn:");
            if !is_warning { continue; }
            let level = if is_error { "error" } else { "warning" };
            let entry = JournalEntry {
                id: Uuid::new_v4().to_string(), timestamp: now(), task_id: task_id_stderr.clone(),
                task_type: task_type_stderr.clone(), level: level.into(), status: if is_error { "error".into() } else { "warning".into() },
                message: format!("stderr: {}", line), error_code: if is_error { Some(crate::error::AppErrorCode::classify_message(&line).as_str().to_string()) } else { None },
                message_key: None, message_value_a: None, message_value_b: None, progress: None,
            };
            append_journal_to(&app_stderr, &journal_cache_stderr, &entry).await;
            let error_code = if is_error {
                Some(crate::error::AppErrorCode::classify_message(&line).as_str())
            } else { None };
            let _ = app_stderr.emit("az:task-event", json!({
                "taskId": task_id_stderr, "taskType": task_type_stderr,
                "event": {
                    "type": if is_error { "error" } else { "log" }, "level": level, "message": line,
                    "errorNamespace": if is_error { Some("askozero.journal-error") } else { None },
                    "errorVersion": if is_error { Some(1u8) } else { None },
                    "errorCode": error_code
                }
            }));
        }
    });

    let app_worker_status = app.clone();
    let task_id_worker_status = task_id.clone();
    let task_type_worker_status = task_type.to_string();
    tokio::spawn(async move {
        // The owned guard lives until the complete Worker process tree has exited.
        // It is intentionally held in the existing task monitor: no extra thread,
        // background service, or permanent resource poller is needed.
        let _gpu_guard = gpu_guard;
        let mut lines = BufReader::new(stdout).lines();
        let mut canceled = false;
        let mut cancellation_cleanup_error: Option<String> = None;
        let mut protocol_failed = false;
        let mut protocol_failure_detail: Option<String> = None;
        let mut handshake_ready = false;
        let mut worker_id: Option<String> = None;
        loop {
            tokio::select! {
                line = lines.next_line() => {
                    match line {
                        Ok(Some(line)) => {
                            let mut parsed = serde_json::from_str::<Value>(&line).unwrap_or_else(|_| json!({"type":"log", "message":line}));
                            sanitize_worker_payload(&mut parsed);
                            let kind = parsed.get("type").and_then(Value::as_str).unwrap_or("log");
                            let valid_protocol = worker_protocol::is_v1_envelope(&parsed, Some(&task_id_monitor));
                            if let Some(id) = parsed.get("workerId").and_then(Value::as_str).filter(|_| valid_protocol) {
                                worker_id = Some(id.to_string());
                            }
                            if kind == "worker_status" {
                                if valid_protocol {
                                    if let Some(status) = worker_protocol::status_from_envelope(&parsed) {
                                        if status == WorkerLifecycleStatus::Ready { handshake_ready = true; }
                                        emit_worker_status(&app_worker_status, &task_id_worker_status, &task_type_worker_status,
                                            &task_id_worker_status, status, pid, worker_id.as_deref(), None, None);
                                    } else {
                                        let detail = "Worker emitted an unknown lifecycle status.";
                                        emit_worker_status(&app_worker_status, &task_id_worker_status, &task_type_worker_status,
                                            &task_id_worker_status, WorkerLifecycleStatus::Error, pid, worker_id.as_deref(),
                                            Some("unsupported"), Some(detail));
                                        protocol_failure_detail = Some(detail.to_string());
                                        protocol_failed = true;
                                        let _ = child.kill().await;
                                        break;
                                    }
                                } else {
                                    let detail = "Worker IPC protocol mismatch or missing request correlation.";
                                    emit_worker_status(&app_worker_status, &task_id_worker_status, &task_type_worker_status,
                                        &task_id_worker_status, WorkerLifecycleStatus::Error, pid, worker_id.as_deref(),
                                        Some("unsupported"), Some(detail));
                                    protocol_failure_detail = Some(detail.to_string());
                                    protocol_failed = true;
                                    let _ = child.kill().await;
                                    break;
                                }
                                continue;
                            }
                            // Legacy records remain visible as diagnostics, but only a
                            // matching v1 envelope may update lifecycle state or trusted error metadata.
                            if parsed.get("protocolNamespace").is_some() && !valid_protocol {
                                emit_worker_status(&app_worker_status, &task_id_worker_status, &task_type_worker_status,
                                    &task_id_worker_status, WorkerLifecycleStatus::Error, pid, worker_id.as_deref(),
                                    Some("unsupported"), Some("Worker IPC protocol version or request ID does not match the application."));
                                protocol_failed = true;
                                let _ = child.kill().await;
                                break;
                            }
                            let message = parsed.get("message").and_then(Value::as_str)
                                .or_else(|| parsed.get("diagnostic").and_then(Value::as_str))
                                .or_else(|| parsed.get("stage").and_then(Value::as_str))
                                .or_else(|| parsed.get("path").and_then(Value::as_str))
                                .unwrap_or(kind).to_string();
                            let progress = parsed.get("progress").and_then(Value::as_f64);
                            let level = parsed.get("level").and_then(Value::as_str).unwrap_or(if kind == "error" || kind == "frame_error" { "error" } else { "info" });
                            let status = if kind == "error" || kind == "frame_error" { "warning" } else { "running" };
                            let worker_error_code = valid_protocol
                                && parsed.get("errorNamespace").and_then(Value::as_str) == Some(worker_protocol::WORKER_ERROR_NAMESPACE)
                                && parsed.get("errorVersion").and_then(Value::as_u64) == Some(worker_protocol::WORKER_ERROR_VERSION);
                            let error_code = if worker_error_code {
                                parsed.get("errorCode").and_then(Value::as_str).and_then(crate::error::AppErrorCode::from_str).map(|code| code.as_str().to_string())
                            } else if level == "error" || kind == "error" || kind == "frame_error" {
                                Some(crate::error::AppErrorCode::classify_message(&message).as_str().to_string())
                            } else { None };
                            let (message_key, message_value_a, message_value_b) = worker_message_metadata(&parsed);
                            let entry = JournalEntry {
                                id: Uuid::new_v4().to_string(), timestamp: now(), task_id: task_id_monitor.clone(),
                                task_type: task_type_monitor.clone(), level: level.to_string(), status: status.to_string(),
                                message: message.clone(), error_code, message_key, message_value_a, message_value_b, progress,
                            };
                            append_journal_to(&app_monitor, &journal_cache, &entry).await;
                            let _ = app_monitor.emit("az:task-event", json!({
                                "taskId": task_id_monitor,
                                "taskType": task_type_monitor,
                                "requestId": task_id_monitor,
                                "event": parsed
                            }));
                        }
                        Ok(None) => break,
                        Err(error) => {
                            let message = format!("Ошибка чтения журнала worker: {error}");
                            let entry = JournalEntry { id: Uuid::new_v4().to_string(), timestamp: now(), task_id: task_id_monitor.clone(), task_type: task_type_monitor.clone(), level: "error".into(), status: "error".into(), error_code: Some(crate::error::AppErrorCode::classify_message(&message).as_str().to_string()), message: message.clone(), message_key: Some("workerOutputReadFailed".into()), message_value_a: None, message_value_b: None, progress: None };
                            append_journal_to(&app_monitor, &journal_cache, &entry).await;
                            protocol_failure_detail = Some(message);
                            protocol_failed = true;
                            let _ = child.kill().await;
                            break;
                        }
                    }
                }
                _ = &mut cancel_rx => {
                    canceled = true;
                    #[cfg(windows)]
                    {
                        if let Some(job) = worker_process_tree.as_ref() {
                            let job_for_wait = std::sync::Arc::clone(job);
                            let first_attempt = match job.terminate() {
                                Ok(()) => tokio::task::spawn_blocking(move || job_for_wait.wait_until_empty(std::time::Duration::from_secs(8))).await
                                    .unwrap_or_else(|error| Err(format!("Job Object wait task failed: {error}"))),
                                Err(error) => Err(error),
                            };
                            if let Err(first_error) = first_attempt {
                                eprintln!("[ASKOZERO][PROCESS_TREE][WARN] Initial Job Object shutdown did not complete for Worker PID {:?}: {first_error}; invoking taskkill /T /F and verifying the Job again.", pid);
                                if let Some(worker_pid) = pid {
                                    if let Err(fallback_error) = terminate_worker_tree_fallback(worker_pid).await {
                                        eprintln!("[ASKOZERO][PROCESS_TREE][WARN] taskkill fallback returned an error: {fallback_error}");
                                    }
                                }
                                let job_for_retry = std::sync::Arc::clone(job);
                                let fallback_wait = tokio::task::spawn_blocking(move || job_for_retry.wait_until_empty(std::time::Duration::from_secs(8))).await
                                    .unwrap_or_else(|error| Err(format!("Post-taskkill Job Object wait failed: {error}")));
                                if let Err(fallback_wait_error) = fallback_wait {
                                    eprintln!("[ASKOZERO][PROCESS_TREE][WARN] Job Object still contains processes after taskkill fallback: {fallback_wait_error}; retrying TerminateJobObject.");
                                    let retry_termination = job.terminate();
                                    let job_for_final_wait = std::sync::Arc::clone(job);
                                    let final_wait = if let Err(error) = retry_termination {
                                        Err(format!("Second TerminateJobObject attempt failed: {error}"))
                                    } else {
                                        tokio::task::spawn_blocking(move || job_for_final_wait.wait_until_empty(std::time::Duration::from_secs(8))).await
                                            .unwrap_or_else(|error| Err(format!("Final Job Object wait failed: {error}")))
                                    };
                                    if let Err(final_error) = final_wait {
                                        let detail = format!("Could not verify that all image-engine processes exited after Stop (initial={first_error}; fallback={fallback_wait_error}; final={final_error}).");
                                        eprintln!("[ASKOZERO][PROCESS_TREE][CRITICAL] {detail}");
                                        cancellation_cleanup_error = Some(detail);
                                    } else {
                                        eprintln!("[ASKOZERO][PROCESS_TREE] All generation processes exited after the second Job Object termination.");
                                    }
                                } else {
                                    eprintln!("[ASKOZERO][PROCESS_TREE] All generation processes exited after taskkill fallback.");
                                }
                            } else {
                                eprintln!("[ASKOZERO][PROCESS_TREE] All processes in the generation Job Object have exited.");
                            }
                            let _ = child.kill().await;
                        } else if let Some(worker_pid) = pid {
                            // Defensive only: Windows startup fails closed if a Job Object cannot be attached.
                            if let Err(error) = terminate_worker_tree_fallback(worker_pid).await {
                                let detail = format!("taskkill fallback failed for Worker PID {worker_pid}: {error}");
                                eprintln!("[ASKOZERO][PROCESS_TREE][CRITICAL] {detail}");
                                cancellation_cleanup_error = Some(detail);
                            }
                            let _ = child.kill().await;
                        } else {
                            cancellation_cleanup_error = Some("Worker PID was unavailable; could not verify process-tree termination.".into());
                            let _ = child.kill().await;
                        }
                    }
                    #[cfg(not(windows))]
                    {
                        let _ = child.kill().await;
                    }
                    break;
                }
            }
        }
        let exit = child.wait().await;
        let code = exit.ok().and_then(|status| status.code());
        if code == Some(0) && !canceled && !handshake_ready {
            protocol_failure_detail = Some("Worker exited without completing the protocol v1 ready handshake.".to_string());
            protocol_failed = true;
        }
        let success = code == Some(0) && !canceled && !protocol_failed;
        let cancellation_confirmed = canceled && cancellation_cleanup_error.is_none();
        let final_status = if cancellation_confirmed { "cancelled" } else if success { "completed" } else { "failed" };
        let final_message_key = if cancellation_confirmed { "taskCancelled" } else if success { "taskFinished" } else { "taskFailed" };
        let lifecycle_status = if success || cancellation_confirmed { WorkerLifecycleStatus::Stopped } else { WorkerLifecycleStatus::Error };
        let final_diagnostic = if protocol_failed {
            Some(protocol_failure_detail.unwrap_or_else(|| "Worker protocol v1 failed before task completion.".to_string()))
        } else if let Some(cleanup_error) = cancellation_cleanup_error.as_deref() {
            Some(cleanup_error.to_string())
        } else if success || cancellation_confirmed {
            None
        } else {
            Some(format!("Worker exited with code {:?}.", code))
        };
        emit_worker_status(&app_worker_status, &task_id_worker_status, &task_type_worker_status,
            &task_id_worker_status, lifecycle_status, pid, worker_id.as_deref(),
            if success || cancellation_confirmed { None } else { Some("process_failed") }, final_diagnostic.as_deref());
        let entry = JournalEntry {
            id: Uuid::new_v4().to_string(), timestamp: now(), task_id: task_id_monitor.clone(), task_type: task_type_monitor.clone(),
            level: if success { "success".into() } else { "warning".into() }, status: final_status.into(),
            message: if cancellation_confirmed { "Задача остановлена пользователем".into() }
                else if cancellation_cleanup_error.is_some() { "Не удалось подтвердить завершение всех процессов задачи после остановки".into() }
                else if success { "Задача завершена успешно".into() }
                else if task_type_monitor == "image_generation" && code == Some(4) { "Генерация завершилась без изображений. Причина отказа кадра записана в событиях задачи выше.".into() }
                else { format!("Задача завершилась с кодом {}", code.map(|value| value.to_string()).unwrap_or_else(|| "неизвестен".into())) },
            error_code: None,
            message_key: Some(final_message_key.to_string()),
            message_value_a: None, message_value_b: None,
            progress: if success { Some(100.0) } else { None },
        };
        append_journal_to(&app_monitor, &journal_cache, &entry).await;
        let _ = app_monitor.emit("az:task-finished", json!({"taskId":task_id_monitor,"status":final_status,"exitCode":code}));
        let mut tasks = cancel_map.lock().await;
        tasks.remove(&task_id_monitor);
    });
    Ok(task_id)
}

/// Build optional llama.cpp flags only when the selected binary advertises them.
/// This prevents settings saved in ASKOZERO from being blindly passed to older builds.
fn llama_runtime_options(profile: &crate::config::ModelProfile, help: &str) -> Result<Vec<String>, String> {
    let supports = |flag: &str| help.split(|ch: char| ch.is_whitespace() || ch == ',' || ch == '=')
        .any(|token| token == flag);
    let mut args = Vec::new();

    // Give the local OpenAI-compatible endpoint a stable model ID matching the
    // profile's selected model name. Older llama-server builds may not expose
    // --alias; in that case the real /v1/models ID remains authoritative.
    if !profile.model.trim().is_empty() && supports("--alias") {
        args.extend(["--alias".into(), profile.model.trim().to_string()]);
    }

    if !matches!(profile.flash_attention.as_str(), "auto" | "on" | "off") {
        return Err("Недопустимое значение Flash Attention. Используйте авто, включить или выключить.".into());
    }
    if !matches!(profile.fit_mode.as_str(), "auto" | "on" | "off") {
        return Err("Недопустимое значение подгонки под память. Используйте авто, включить или выключить.".into());
    }
    let allowed_cache_types = ["f32", "f16", "bf16", "f8_e4m3", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1"];
    if !allowed_cache_types.contains(&profile.kv_cache_type_k.as_str()) || !allowed_cache_types.contains(&profile.kv_cache_type_v.as_str()) {
        return Err("Недопустимый тип KV-cache. Проверьте выбранные типы K и V.".into());
    }
    if !matches!(profile.load_mode.as_str(), "auto" | "none" | "mmap" | "mlock" | "mmap+mlock" | "dio") {
        return Err("Недопустимый режим загрузки модели.".into());
    }
    if profile.moe_cache_mib > 131072 {
        return Err("Размер кэша MoE превышает безопасный предел 131072 МиБ.".into());
    }
    if profile.threads > 512 || profile.threads_batch > 512 {
        return Err("Число CPU-потоков должно быть 0 (авто) или не более 512.".into());
    }
    if profile.batch_size > 8192 || profile.ubatch_size > 8192 {
        return Err("Размер batch/microbatch должен быть 0 (авто) или не более 8192.".into());
    }
    if profile.batch_size > 0 && profile.ubatch_size > profile.batch_size {
        return Err("Microbatch не может быть больше batch.".into());
    }

    // CPU and batch options are opt-in. Zero preserves llama.cpp's own defaults;
    // non-zero values are passed only when the exact selected binary advertises them.
    for (value, long_flag, short_flag, label) in [
        (profile.threads, "--threads", "-t", "CPU threads"),
        (profile.threads_batch, "--threads-batch", "-tb", "batch threads"),
        (profile.batch_size, "--batch-size", "-b", "batch size"),
        (profile.ubatch_size, "--ubatch-size", "-ub", "microbatch size"),
    ] {
        if value == 0 { continue; }
        let supported = supports(long_flag) || supports(short_flag);
        if !supported {
            return Err(format!("Выбранная сборка llama.cpp не сообщает поддержку параметра {label}; установите 0 (авто) или выберите совместимую сборку."));
        }
        let flag = if supports(long_flag) { long_flag } else { short_flag };
        args.extend([flag.to_string(), value.to_string()]);
    }

    if profile.flash_attention != "auto" {
        if !supports("--flash-attn") { return Err("Выбранная сборка llama.cpp не сообщает поддержку Flash Attention; обновите движок или верните режим «Авто».".into()); }
        args.extend(["--flash-attn".into(), profile.flash_attention.clone()]);
    }
    if profile.kv_cache_type_k != "f16" {
        if !supports("--cache-type-k") { return Err("Выбранная сборка llama.cpp не сообщает поддержку настройки KV-cache K.".into()); }
        args.extend(["--cache-type-k".into(), profile.kv_cache_type_k.clone()]);
    }
    if profile.kv_cache_type_v != "f16" {
        if !supports("--cache-type-v") { return Err("Выбранная сборка llama.cpp не сообщает поддержку настройки KV-cache V.".into()); }
        args.extend(["--cache-type-v".into(), profile.kv_cache_type_v.clone()]);
    }
    if profile.load_mode != "auto" {
        if !supports("--load-mode") { return Err("Выбранная сборка llama.cpp не сообщает поддержку режима загрузки модели.".into()); }
        args.extend(["--load-mode".into(), profile.load_mode.clone()]);
    }
    if !profile.kv_offload {
        if supports("--no-kv-offload") { args.push("--no-kv-offload".into()); }
        else if supports("-nkvo") { args.push("-nkvo".into()); }
        else { return Err("Эта сборка llama.cpp не сообщает поддержку отключения KV-cache offload.".into()); }
    }
    if profile.fit_mode != "auto" {
        if !supports("--fit") { return Err("Эта сборка llama.cpp не сообщает поддержку автоматической подгонки параметров под память (--fit). Верните режим «Авто» или обновите движок.".into()); }
        args.extend(["--fit".into(), profile.fit_mode.clone()]);
    }
    if profile.cpu_moe && profile.cpu_moe_layers > 0 {
        return Err("Выберите либо «все эксперты на CPU», либо число первых MoE-слоёв — одновременно оба режима не используются.".into());
    }
    if profile.cpu_moe {
        if !supports("--cpu-moe") { return Err("Эта сборка llama.cpp не сообщает поддержку --cpu-moe.".into()); }
        args.push("--cpu-moe".into());
    } else if profile.cpu_moe_layers > 0 {
        if !supports("--n-cpu-moe") { return Err("Эта сборка llama.cpp не сообщает поддержку --n-cpu-moe.".into()); }
        args.extend(["--n-cpu-moe".into(), profile.cpu_moe_layers.to_string()]);
    }
    if profile.moe_cache_mib > 0 {
        if !supports("--moe-cache-mib") { return Err("Эта сборка llama.cpp не сообщает поддержку MoE cache.".into()); }
        args.extend(["--moe-cache-mib".into(), profile.moe_cache_mib.to_string()]);
    }

    // LoRA is optional and is applied only when the selected local llama-server
    // explicitly advertises the relevant CLI capability. PEFT SafeTensors are
    // intentionally rejected: llama.cpp expects a compatible GGUF adapter.
    let lora_path = profile.lora_adapter_path.trim();
    if !lora_path.is_empty() {
        let adapter_path = std::path::Path::new(lora_path);
        if !adapter_path.is_file() {
            return Err(format!("Файл LoRA-адаптера не найден: {}", adapter_path.display()));
        }
        if !adapter_path.extension().is_some_and(|ext| ext.eq_ignore_ascii_case("gguf")) {
            return Err("llama.cpp принимает GGUF LoRA-адаптеры. PEFT SafeTensors нужно предварительно преобразовать в GGUF; напрямую подключить adapter_model.safetensors нельзя.".into());
        }
        if !profile.lora_adapter_scale.is_finite() || !(0.0..=4.0).contains(&profile.lora_adapter_scale) {
            return Err("Множитель LoRA должен быть числом от 0 до 4.".into());
        }
        if (profile.lora_adapter_scale - 1.0).abs() > f64::EPSILON {
            if !supports("--lora-scaled") {
                return Err("Выбранная сборка llama.cpp не сообщает поддержку --lora-scaled. Установите множитель 1,0 или обновите движок.".into());
            }
            args.extend(["--lora-scaled".into(), lora_path.to_string(), profile.lora_adapter_scale.to_string()]);
        } else {
            if !supports("--lora") {
                return Err("Выбранная сборка llama.cpp не сообщает поддержку --lora; адаптер не был применён.".into());
            }
            args.extend(["--lora".into(), lora_path.to_string()]);
        }
    }
    Ok(args)
}

const MAX_EXTERNAL_HELP_STDOUT_BYTES: usize = 1024 * 1024;
const MAX_EXTERNAL_HELP_STDERR_BYTES: usize = 256 * 1024;
const EXTERNAL_HELP_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(8);

/// A bounded result for an external child process. The streams are always drained
/// concurrently, but only their configured prefixes are retained in memory.
pub(crate) struct BoundedProcessOutput {
    pub status: std::process::ExitStatus,
    pub stdout: Vec<u8>,
    pub stdout_exceeded: bool,
    pub stderr: Vec<u8>,
    pub stderr_exceeded: bool,
}

/// Retain only a bounded prefix while continuing to drain the pipe. A child
/// process must not be able to allocate unbounded memory or block on a full pipe.
async fn read_process_pipe_capped<R>(
    mut reader: R,
    max_bytes: usize,
    stream_name: &str,
) -> Result<(Vec<u8>, bool), String>
where
    R: AsyncRead + Unpin,
{
    let mut output = Vec::with_capacity(max_bytes.min(64 * 1024));
    let mut chunk = [0u8; 16 * 1024];
    let mut exceeded = false;
    loop {
        let count = reader.read(&mut chunk).await
            .map_err(|error| format!("Не удалось прочитать поток {stream_name}: {error}"))?;
        if count == 0 { break; }
        if !exceeded {
            let keep = count.min(max_bytes.saturating_sub(output.len()));
            output.extend_from_slice(&chunk[..keep]);
            exceeded = keep < count;
        }
        // Continue draining after the cap so the child cannot block on a full pipe.
    }
    Ok((output, exceeded))
}

/// Waits for the child while draining stdout and stderr. Callers must wrap this
/// future in tokio::time::timeout; the Command must use kill_on_drop(true).
pub(crate) async fn wait_for_process_output_capped(
    mut child: tokio::process::Child,
    max_stdout_bytes: usize,
    max_stderr_bytes: usize,
    component_label: &str,
) -> Result<BoundedProcessOutput, String> {
    let stdout = child.stdout.take()
        .ok_or_else(|| format!("{component_label} не предоставил поток stdout"))?;
    let stderr = child.stderr.take()
        .ok_or_else(|| format!("{component_label} не предоставил поток stderr"))?;
    let (stdout_result, stderr_result, status_result) = tokio::join!(
        read_process_pipe_capped(stdout, max_stdout_bytes, "stdout"),
        read_process_pipe_capped(stderr, max_stderr_bytes, "stderr"),
        child.wait(),
    );
    let (stdout, stdout_exceeded) = stdout_result?;
    let (stderr, stderr_exceeded) = stderr_result?;
    let status = status_result
        .map_err(|error| format!("Не удалось получить статус {component_label}: {error}"))?;
    Ok(BoundedProcessOutput { status, stdout, stdout_exceeded, stderr, stderr_exceeded })
}

/// Drain a child process while monitoring a file it is expected to create.
/// Dropping the pinned process future drops Child; callers must enable kill_on_drop(true).
pub(crate) async fn wait_for_process_output_capped_with_file_limit(
    child: tokio::process::Child,
    max_stdout_bytes: usize,
    max_stderr_bytes: usize,
    component_label: &str,
    output_path: &Path,
    max_file_bytes: u64,
) -> Result<BoundedProcessOutput, String> {
    let process = wait_for_process_output_capped(child, max_stdout_bytes, max_stderr_bytes, component_label);
    tokio::pin!(process);
    loop {
        tokio::select! {
            result = &mut process => return result,
            _ = tokio::time::sleep(std::time::Duration::from_millis(50)) => {
                match tokio::fs::metadata(output_path).await {
                    Ok(metadata) if metadata.len() > max_file_bytes => {
                        return Err(format!(
                            "{component_label} превысил допустимый размер выходного файла ({} МиБ). Процесс остановлен.",
                            max_file_bytes / (1024 * 1024),
                        ));
                    }
                    Ok(_) => {}
                    Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                    Err(error) => return Err(format!("Не удалось проверить размер файла {component_label}: {error}")),
                }
            }
        }
    }
}

pub(crate) async fn inspect_external_executable_help(
    executable: &Path,
    component_label: &str,
) -> Result<(bool, String), String> {
    let mut command = Command::new(executable);
    command.arg("--help").stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let child = command.spawn()
        .map_err(|error| format!("Не удалось запустить проверку {component_label} --help: {error}"))?;
    let output = tokio::time::timeout(
        EXTERNAL_HELP_TIMEOUT,
        wait_for_process_output_capped(child, MAX_EXTERNAL_HELP_STDOUT_BYTES, MAX_EXTERNAL_HELP_STDERR_BYTES, component_label),
    ).await.map_err(|_| format!("Проверка возможностей {component_label} превысила лимит 8 секунд; процесс остановлен."))??;

    if output.stdout_exceeded || output.stderr_exceeded {
        return Err(format!(
            "{component_label} вернул слишком большой вывод --help (лимиты: {} МиБ stdout и {} КиБ stderr). Запуск отменён для защиты памяти.",
            MAX_EXTERNAL_HELP_STDOUT_BYTES / (1024 * 1024),
            MAX_EXTERNAL_HELP_STDERR_BYTES / 1024,
        ));
    }

    let help = format!("{}\n{}", String::from_utf8_lossy(&output.stdout), String::from_utf8_lossy(&output.stderr));
    if help.trim().is_empty() {
        return Err(format!(
            "{component_label} не вернул описание параметров --help (код завершения: {}). Проверьте выбранный исполняемый файл.",
            output.status.code().map(|code| code.to_string()).unwrap_or_else(|| "неизвестен".into()),
        ));
    }
    Ok((output.status.success(), help))
}

async fn inspect_llama_help(executable: &Path) -> Result<String, String> {
    inspect_external_executable_help(executable, "llama-server")
        .await.map(|(_, help)| help)
}

fn is_loopback_host(host: &str) -> bool {
    let normalized = host.trim().trim_start_matches('[').trim_end_matches(']');
    normalized.eq_ignore_ascii_case("localhost")
        || normalized.to_ascii_lowercase().ends_with(".localhost")
        || normalized == "127.0.0.1"
        || normalized == "::1"
}

/// Returns true only for a local inference endpoint that is likely to occupy GPU memory.
/// Remote endpoints and explicitly CPU-only local profiles do not block Media Studio.
pub fn profile_uses_local_gpu(profile: &crate::config::ModelProfile) -> bool {
    if profile.compute_device.trim().eq_ignore_ascii_case("cpu") {
        return false;
    }
    if profile.provider_id.eq_ignore_ascii_case("llama_cpp") && profile.gpu_layers == 0 {
        return false;
    }
    let Ok(base) = url::Url::parse(profile.base_url.trim()) else { return false; };
    base.host_str().is_some_and(is_loopback_host)
}

/// Temporarily unload only ASKOZERO-owned local llama-server children before a
/// local media task. The next local chat request may start the configured profile again.
async fn suspend_managed_llama_servers_for_media(
    app: &AppHandle,
    state: &AppState,
    profiles: &[crate::config::ModelProfile],
) -> Result<usize, String> {
    let mut stopped = 0usize;
    for profile in profiles {
        if !profile.provider_id.eq_ignore_ascii_case("llama_cpp")
            || !profile.server_auto_start
            || !profile_uses_local_gpu(profile)
        {
            continue;
        }
        let child = state.managed_llama_servers.lock().await.remove(&profile.id);
        let Some(mut child) = child else { continue; };
        if let Err(error) = child.kill().await {
            let still_running = child.try_wait().ok().flatten().is_none();
            if still_running {
                state.managed_llama_servers.lock().await.insert(profile.id.clone(), child);
                return Err(format!(
                    "Не удалось временно освободить GPU: управляемый llama-server профиля «{}» не остановлен: {error}",
                    profile.name
                ));
            }
        }
        let _ = child.wait().await;
        // Keep managed_llama_profile_ids intact. This is a temporary resource
        // unload, not a user Stop action; ensure_profile_server may restart it.
        stopped = stopped.saturating_add(1);
        record_event(
            app,
            state,
            "runtime",
            "info",
            "managed_server_temporarily_unloaded",
            format!(
                "Управляемый llama-server профиля «{}» временно выгружен перед локальной media-задачей для освобождения видеопамяти. Он запустится снова при следующем локальном запросе, если автозапуск включён.",
                profile.name
            ),
        ).await;
    }
    Ok(stopped)
}

/// Stops one ACE-Step child owned by ASKOZERO. The LM state is cleared only
/// after the child has actually exited, so a failed stop never loses lifecycle metadata.
async fn stop_managed_audio_endpoint(
    app: &AppHandle,
    state: &AppState,
    endpoint: &str,
    reason: &str,
) -> Result<bool, String> {
    let child = state.managed_audio_servers.lock().await.remove(endpoint);
    let Some(mut child) = child else { return Ok(false); };
    if let Err(error) = child.kill().await {
        let still_running = child.try_wait().ok().flatten().is_none();
        if still_running {
            state.managed_audio_servers.lock().await.insert(endpoint.to_string(), child);
            return Err(format!("Не удалось остановить управляемый ACE-Step ({endpoint}): {error}"));
        }
    }
    let _ = child.wait().await;
    state.managed_audio_lm_models.lock().await.remove(endpoint);
    record_event(
        app,
        state,
        "runtime",
        "info",
        "managed_audio_server_temporarily_unloaded",
        format!("Управляемый локальный ACE-Step API ({endpoint}) временно остановлен: {reason}. Он запустится снова при следующей аудиозадаче."),
    ).await;
    Ok(true)
}

/// Stops only local ACE-Step API children created and owned by ASKOZERO.
/// External ACE-Step/ComfyUI servers are never inspected beyond normal HTTP requests.
pub async fn suspend_managed_audio_server_for_gpu_task(
    app: &AppHandle,
    state: &AppState,
) -> Result<usize, String> {
    let endpoints = state.managed_audio_servers.lock().await.keys().cloned().collect::<Vec<_>>();
    let mut stopped = 0usize;
    for endpoint in endpoints {
        if stop_managed_audio_endpoint(
            app, state, &endpoint, "освобождение видеопамяти для локальной GPU-задачи",
        ).await? {
            stopped = stopped.saturating_add(1);
        }
    }
    Ok(stopped)
}

/// Shared local-GPU media handoff. Stops only child processes owned by ASKOZERO.
pub async fn suspend_managed_gpu_servers_for_media(
    app: &AppHandle,
    state: &AppState,
    profiles: &[crate::config::ModelProfile],
) -> Result<usize, String> {
    let llama = suspend_managed_llama_servers_for_media(app, state, profiles).await?;
    let audio = suspend_managed_audio_server_for_gpu_task(app, state).await?;
    Ok(llama.saturating_add(audio))
}

fn directory_has_entries(path: &Path) -> bool {
    std::fs::read_dir(path).ok().and_then(|mut entries| entries.next()).is_some()
}

/// ACE-Step's API resolves model identifiers under `<engine>/checkpoints` and
/// calls its downloader when a directory is absent. Accept only real local
/// checkpoint directories so an app-managed launch never silently downloads
/// model weights from Hugging Face/ModelScope.
fn resolve_ace_step_checkpoint(
    checkpoints: &Path,
    configured: &str,
    default_name: Option<&str>,
    label: &str,
) -> Result<PathBuf, String> {
    let configured = configured.trim();
    let candidate = if configured.is_empty() {
        let Some(default_name) = default_name else {
            return Err(format!("Для {label} выберите локальную папку модели в checkpoints. ASKOZERO не скачивает веса автоматически."));
        };
        checkpoints.join(default_name)
    } else {
        let value = PathBuf::from(configured);
        if value.is_absolute() { value } else { checkpoints.join(value) }
    };
    let checkpoints_root = checkpoints.canonicalize().map_err(|_| format!(
        "В установке ACE-Step не найдена папка checkpoints: {}. Установите модели и VAE локально.",
        checkpoints.display()
    ))?;
    let resolved = candidate.canonicalize().map_err(|_| format!(
        "Не найдена локальная папка {label}: {}. Поместите её в {}. Автоматическое скачивание отключено.",
        candidate.display(), checkpoints_root.display()
    ))?;
    if !resolved.starts_with(&checkpoints_root) {
        return Err(format!(
            "Папка {label} должна находиться внутри {}. Это необходимо, чтобы ACE-Step использовал локальные веса без попыток скачать их заново.",
            checkpoints_root.display()
        ));
    }
    if !resolved.is_dir() || !directory_has_entries(&resolved) {
        return Err(format!(
            "Папка {label} пуста или не является каталогом: {}. Выберите папку с установленными весами.",
            resolved.display()
        ));
    }
    Ok(resolved)
}

fn resolve_ace_step_lm_path(settings: &crate::config::AudioSettings) -> Result<PathBuf, String> {
    let root = PathBuf::from(settings.engine_root.trim());
    if settings.engine_root.trim().is_empty() || !root.is_dir() {
        return Err("Укажите существующую папку установленного ACE-Step, чтобы проверить локальную 5Hz LM.".into());
    }
    resolve_ace_step_checkpoint(&root.join("checkpoints"), &settings.lm_model, None, "5Hz LM")
}

fn resolve_ace_step_python(settings: &crate::config::AudioSettings, root: &Path) -> Result<PathBuf, String> {
    if !settings.python_executable.trim().is_empty() {
        let configured = PathBuf::from(settings.python_executable.trim());
        if configured.is_file() { return Ok(configured); }
        return Err(format!("Не найден Python ACE-Step: {}", configured.display()));
    }
    let candidates = [
        root.join(".venv/Scripts/python.exe"),
        root.join("venv/Scripts/python.exe"),
        root.join(".venv/bin/python"),
        root.join("venv/bin/python"),
        root.join(".venv/bin/python3"),
        root.join("venv/bin/python3"),
    ];
    candidates.into_iter().find(|candidate| candidate.is_file()).ok_or_else(||
        "Не найден Python в .venv/venv ACE-Step. Укажите интерпретатор Python из среды установленного движка.".into()
    )
}

fn audio_api_endpoint(base: &url::Url, path: &str) -> Result<url::Url, String> {
    let mut endpoint = base.clone();
    let base_path = endpoint.path().trim_end_matches('/');
    endpoint.set_path(&format!("{base_path}/{path}"));
    endpoint.set_query(None);
    endpoint.set_fragment(None);
    Ok(endpoint)
}

async fn probe_ace_step_health(base: &url::Url, api_key: Option<&str>, timeout: std::time::Duration) -> bool {
    let Ok(client) = reqwest::Client::builder()
        .connect_timeout(timeout.min(std::time::Duration::from_secs(2)))
        .timeout(timeout)
        .build() else { return false; };
    let Ok(url) = audio_api_endpoint(base, "health") else { return false; };
    let mut request = client.get(url);
    if let Some(key) = api_key.filter(|value| !value.is_empty()) {
        request = request.bearer_auth(key);
    }
    let Ok(response) = request.send().await else { return false; };
    if !response.status().is_success() { return false; }
    let Ok(payload) = response.json::<Value>().await else { return false; };
    payload.get("data").and_then(|data| data.get("status")).and_then(Value::as_str)
        .is_some_and(|status| status.eq_ignore_ascii_case("ok"))
        && payload.get("data").and_then(|data| data.get("service")).and_then(Value::as_str)
            .is_some_and(|service| service.to_ascii_lowercase().contains("ace-step"))
}

/// Starts the user's separately installed ACE-Step API only for a loopback endpoint.
/// The server runs in offline mode: if local model weights are missing it fails visibly
/// instead of downloading them. A healthy existing API remains externally owned.
async fn ensure_managed_ace_step_server(
    app: &AppHandle,
    state: &AppState,
    settings: &crate::config::AudioSettings,
    base: &url::Url,
    initialize_lm: bool,
) -> Result<bool, String> {
    let host = base.host_str().ok_or_else(|| "В URL ACE-Step не указан адрес сервера".to_string())?;
    if !is_loopback_host(host) { return Ok(false); }
    let endpoint_key = base.as_str().trim_end_matches('/').to_ascii_lowercase();
    let api_key = if settings.api_key_env.trim().is_empty() {
        None
    } else {
        Some(std::env::var(settings.api_key_env.trim()).map_err(|_| format!(
            "Переменная окружения {} не задана; локальный ACE-Step не может пройти авторизацию.",
            settings.api_key_env.trim()
        ))?)
    };

    if probe_ace_step_health(base, api_key.as_deref(), std::time::Duration::from_secs(3)).await {
        // A healthy external API is left entirely alone. For our own process,
        // restart only when Thinking is newly requested but the 5Hz LM was not
        // loaded at launch; the API does not hot-swap that model safely.
        let (is_managed, stale_child) = {
            let mut managed = state.managed_audio_servers.lock().await;
            match managed.get_mut(&endpoint_key) {
                Some(child) => match child.try_wait() {
                    Ok(None) => (true, false),
                    Ok(Some(_)) | Err(_) => { managed.remove(&endpoint_key); (false, true) }
                },
                None => (false, false),
            }
        };
        if stale_child {
            state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
        }
        // A different application may have taken over the port after our child
        // exited. A healthy endpoint is external unless our own child is alive.
        if !is_managed { return Ok(false); }
        let desired_lm_path = if initialize_lm {
            Some(resolve_ace_step_lm_path(settings)?.to_string_lossy().to_string())
        } else { None };
        let loaded_lm_path = state.managed_audio_lm_models.lock().await.get(&endpoint_key).cloned();
        if initialize_lm && loaded_lm_path.as_deref() != desired_lm_path.as_deref() {
            stop_managed_audio_endpoint(
                app, state, &endpoint_key,
                "для режима Thinking или смены 5Hz LM требуется перезапуск с выбранной локальной моделью",
            ).await?;
        } else {
            return Ok(true);
        }
    }

    // If our own server is still initializing, wait for that instance instead
    // of reporting its occupied port as an unrelated external service.
    let (managed_child_running, stale_child) = {
        let mut managed = state.managed_audio_servers.lock().await;
        match managed.get_mut(&endpoint_key) {
            Some(child) => match child.try_wait() {
                Ok(None) => (true, false),
                Ok(Some(_)) | Err(_) => { managed.remove(&endpoint_key); (false, true) }
            },
            None => (false, false),
        }
    };
    if stale_child {
        state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
    }
    let desired_lm_path = if initialize_lm && managed_child_running {
        Some(resolve_ace_step_lm_path(settings)?.to_string_lossy().to_string())
    } else { None };
    let loaded_lm_path = state.managed_audio_lm_models.lock().await.get(&endpoint_key).cloned();
    let restart_for_lm_change = managed_child_running && initialize_lm
        && loaded_lm_path.as_deref() != desired_lm_path.as_deref();
    if restart_for_lm_change {
        stop_managed_audio_endpoint(
            app, state, &endpoint_key,
            "для режима Thinking или смены 5Hz LM требуется перезапуск с выбранной локальной моделью",
        ).await?;
    }
    let managed_child_running = managed_child_running && !restart_for_lm_change;

    if managed_child_running {
        let ready_deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(60);
        loop {
            if probe_ace_step_health(base, api_key.as_deref(), std::time::Duration::from_secs(2)).await {
                return Ok(true);
            }
            let (still_running, stale_child) = {
                let mut managed = state.managed_audio_servers.lock().await;
                match managed.get_mut(&endpoint_key) {
                    Some(child) => match child.try_wait() {
                        Ok(None) => (true, false),
                        Ok(Some(_)) | Err(_) => { managed.remove(&endpoint_key); (false, true) }
                    },
                    None => (false, false),
                }
            };
            if stale_child {
                state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
            }
            if !still_running { break; }
            if tokio::time::Instant::now() >= ready_deadline {
                return Err("Управляемый ACE-Step продолжает запускаться, но API не стал готов за 60 секунд. Проверьте журнал ace-step-api.log.".into());
            }
            tokio::time::sleep(std::time::Duration::from_millis(750)).await;
        }
    }

    let port = base.port_or_known_default().unwrap_or(8001);
    let port_in_use = tokio::time::timeout(
        std::time::Duration::from_millis(350),
        tokio::net::TcpStream::connect((host, port)),
    ).await.is_ok_and(|result| result.is_ok());
    if port_in_use {
        return Err(format!(
            "Порт {port} занят, но на нём не обнаружен совместимый ACE-Step API. ASKOZERO не будет запускать второй сервер поверх неизвестного процесса. Проверьте endpoint или выберите свободный порт."
        ));
    }
    if !settings.auto_start {
        return Err("Локальный ACE-Step API недоступен, а автоматический запуск отключён. Включите «Автоматически запускать локальный движок» или запустите API вручную.".into());
    }

    let root = PathBuf::from(settings.engine_root.trim());
    if settings.engine_root.trim().is_empty() || !root.is_dir() {
        return Err("Укажите существующую папку отдельно установленного ACE-Step в поле «Папка движка». ASKOZERO не скачивает и не распаковывает движки самостоятельно.".into());
    }
    let has_package = root.join("acestep").is_dir() || root.join("src/acestep").is_dir() || root.join("pyproject.toml").is_file();
    if !has_package {
        return Err("В выбранной папке не обнаружена установка ACE-Step (пакет acestep или pyproject.toml). Выберите корневую папку движка.".into());
    }
    let python = resolve_ace_step_python(settings, &root)?;
    let checkpoints = root.join("checkpoints");
    let dit_path = resolve_ace_step_checkpoint(
        &checkpoints,
        &settings.model,
        Some("acestep-v15-turbo"),
        "DiT",
    )?;
    let _vae_path = resolve_ace_step_checkpoint(&checkpoints, "vae", None, "VAE")?;
    let lm_path = if initialize_lm {
        Some(resolve_ace_step_checkpoint(&checkpoints, &settings.lm_model, None, "5Hz LM")?)
    } else {
        None
    };
    let log_dir = crate::app_data_dir(app)?.join("logs");
    std::fs::create_dir_all(&log_dir).map_err(|error| format!("Не удалось создать журнал ACE-Step: {error}"))?;
    let log_path = log_dir.join("ace-step-api.log");
    rotate_server_log_if_needed(&log_path)?;
    let initial_log_bytes = std::fs::metadata(&log_path).map(|metadata| metadata.len()).unwrap_or(0);
    let written_bytes = Arc::new(AtomicU64::new(initial_log_bytes.min(SERVER_LOG_FILE_LIMIT_BYTES)));
    let limit_notice_written = Arc::new(AtomicBool::new(initial_log_bytes >= SERVER_LOG_FILE_LIMIT_BYTES));
    let log_file = std::fs::OpenOptions::new().create(true).append(true).open(&log_path)
        .map_err(|error| format!("Не удалось открыть журнал ACE-Step: {error}"))?;
    let log_file = Arc::new(tokio::sync::Mutex::new(tokio::fs::File::from_std(log_file)));

    let mut command = Command::new(&python);
    command.arg("-m").arg("acestep.api_server")
        .arg("--host").arg(host)
        .arg("--port").arg(port.to_string())
        .current_dir(&root)
        .env("ACESTEP_API_HOST", host)
        .env("ACESTEP_API_PORT", port.to_string())
        .env("ACESTEP_API_WORKERS", "1")
        .env("ACESTEP_DEVICE", "auto")
        .env("ACESTEP_NO_INIT", "1")
        .env("ACESTEP_CONFIG_PATH", dit_path.to_string_lossy().as_ref())
        .env("HF_HUB_OFFLINE", "1")
        .env("TRANSFORMERS_OFFLINE", "1")
        .env("MODELSCOPE_OFFLINE", "1")
        .env("HF_HUB_DISABLE_TELEMETRY", "1")
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    if let Some(lm_path) = lm_path.as_ref() {
        command.env("ACESTEP_LM_MODEL_PATH", lm_path.to_string_lossy().as_ref())
            .env("ACESTEP_INIT_LLM", "true");
    } else {
        command.env("ACESTEP_INIT_LLM", "false");
    }
    if let Some(key) = api_key.as_deref() { command.env("ACESTEP_API_KEY", key); }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = command.spawn().map_err(|error| format!(
        "Не удалось запустить локальный ACE-Step через {}: {error}", python.display()
    ))?;
    let pid = child.id();
    if let Some(stdout) = child.stdout.take() {
        tokio::spawn(drain_sanitized_server_stream(stdout, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stdout"));
    }
    if let Some(stderr) = child.stderr.take() {
        tokio::spawn(drain_sanitized_server_stream(stderr, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stderr"));
    }
    {
        let mut managed = state.managed_audio_servers.lock().await;
        // A racing start request must not overwrite the already-owned child.
        if managed.contains_key(&endpoint_key) {
            let _ = child.kill().await;
            let _ = child.wait().await;
        } else {
            managed.insert(endpoint_key.clone(), child);
            if let Some(lm_path) = lm_path.as_ref() {
                state.managed_audio_lm_models.lock().await.insert(endpoint_key.clone(), lm_path.to_string_lossy().to_string());
            } else {
                state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
            }
        }
    }
    record_event(app, state, "audio", "info", "managed_audio_server_starting", format!(
        "Запускается локальный ACE-Step API (PID {}). Модели загружаются только из локальной установки; сетевое скачивание весов отключено.",
        pid.map(|value| value.to_string()).unwrap_or_else(|| "unknown".into())
    )).await;

    let deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(150);
    loop {
        if probe_ace_step_health(base, api_key.as_deref(), std::time::Duration::from_secs(2)).await {
            record_event(app, state, "audio", "info", "managed_audio_server_ready", "Локальный ACE-Step API готов к работе.").await;
            return Ok(true);
        }
        let exited = {
            let mut managed = state.managed_audio_servers.lock().await;
            match managed.get_mut(&endpoint_key) {
                Some(child) => match child.try_wait() {
                    Ok(Some(status)) => Some(status.to_string()),
                    Ok(None) => None,
                    Err(error) => Some(format!("не удалось проверить процесс: {error}")),
                },
                None => Some("управляемый процесс был остановлен".into()),
            }
        };
        if let Some(status) = exited {
            state.managed_audio_servers.lock().await.remove(&endpoint_key);
            state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
            let message = format!("ACE-Step завершился до готовности API ({status}). Проверьте локальные веса, зависимости и журнал: {}. В офлайн-режиме отсутствующие модели не скачиваются.", log_path.display());
            record_event(app, state, "audio", "error", "managed_audio_server_failed", message.clone()).await;
            return Err(message);
        }
        if tokio::time::Instant::now() >= deadline { break; }
        tokio::time::sleep(std::time::Duration::from_millis(750)).await;
    }
    // On timeout terminate only the child registered above.
    let child = state.managed_audio_servers.lock().await.remove(&endpoint_key);
    if let Some(mut child) = child {
        let _ = child.kill().await;
        let _ = child.wait().await;
    }
    state.managed_audio_lm_models.lock().await.remove(&endpoint_key);
    let message = format!("Истекло время запуска ACE-Step API. Проверьте журнал {}. Убедитесь, что все веса и зависимости уже установлены локально.", log_path.display());
    record_event(app, state, "audio", "error", "managed_audio_server_timeout", message.clone()).await;
    Err(message)
}

fn should_block_auto_restart_after_oom(oom_suspended: bool) -> bool {
    oom_suspended
}

fn gpu_layers_arg(value: i32) -> Result<String, String> {
    match value {
        -1 => Ok("auto".into()),
        0..=i32::MAX => Ok(value.to_string()),
        _ => Err("GPU Layers должен быть -1 (авто) или неотрицательным числом.".into()),
    }
}

/// Starts a managed llama-server only for an explicitly configured llama.cpp profile.
/// Other providers are never launched by this function.
pub async fn ensure_profile_server(app: &AppHandle, state: &AppState, profile: &crate::config::ModelProfile) -> Result<(), String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Ok(());
    }

    let base = url::Url::parse(&profile.base_url).map_err(|e| format!("Некорректный URL llama.cpp: {e}"))?;
    let host = base.host_str().ok_or_else(|| "В URL llama.cpp не указан адрес сервера".to_string())?;
    let is_loopback = is_loopback_host(host);
    let host = host.trim_start_matches('[').trim_end_matches(']');
    if !is_loopback {
        // A remote llama.cpp server is a valid manually configured endpoint.
        // Only local endpoints may be started by ASKOZERO.
        return Ok(());
    }
    let port = base.port().unwrap_or(9931);
    let base_url = crate::model_hub::normalize_base_url(&profile.base_url)?;

    // OOM suspension is cleared only by an explicit Start action. Check it
    // before probing the endpoint so a still-exiting server cannot be mistaken
    // for an external server and silently re-enabled by a concurrent request.
    let oom_suspended = state.oom_suspended_profiles.lock().await.contains(&profile.id);
    if should_block_auto_restart_after_oom(oom_suspended) {
        return Err(format!(
            "Локальный сервер профиля «{}» остановлен после нехватки памяти. Автоматический перезапуск приостановлен. Уменьшите контекст или GPU Layers и явно нажмите «Запустить сервер».",
            profile.name
        ));
    }

    // A successful HTTP status is not enough: a proxy, login page or unrelated
    // service can also return 200. Reuse an existing endpoint only after the
    // OpenAI-compatible model-list schema has been validated. An empty but valid
    // list is represented as catalog_empty and is not described as a loaded model.
    let existing_probe = crate::model_hub::discover_models_with_timeout(
        profile, std::time::Duration::from_millis(700), std::time::Duration::from_secs(2),
    ).await;
    if let Ok(models) = existing_probe {
        let managed = state.managed_llama_servers.lock().await.contains_key(&profile.id);
        let status = if models.is_empty() { "catalog_empty" } else { "catalog_available" };
        let level = if models.is_empty() { "warning" } else { "info" };
        if !managed {
            // A valid endpoint is available without a live child owned by this app.
            // Treat it as external and forget any stale ownership/suspension marker.
            state.managed_llama_profile_ids.lock().await.remove(&profile.id);
            state.oom_suspended_profiles.lock().await.remove(&profile.id);
            let endpoint_key = format!("{}|{}", profile.id, base_url.to_lowercase());
            let first_observation = {
                let mut observed = state.observed_external_endpoints.lock().await;
                observed.insert(endpoint_key)
            };
            if first_observation {
                record_event(app, state, "network", level, status, format!(
                    "Внешний llama.cpp endpoint профиля «{}» прошёл проверку формата каталога (моделей: {}). Параметры внешнего процесса ASKOZERO не изменяет; загрузка модели и генерация проверяются отдельно.",
                    profile.name, models.len()
                )).await;
            }
        }
        return Ok(());
    }

    // If the port is occupied by a service that does not provide a valid model
    // catalogue, do not launch a second server over it. Fail visibly instead.
    let port_in_use = tokio::time::timeout(
        std::time::Duration::from_millis(350),
        tokio::net::TcpStream::connect((host, port)),
    ).await.is_ok_and(|result| result.is_ok());
    if port_in_use {
        let message = format!("Порт llama.cpp профиля «{}» занят, но endpoint не вернул корректный каталог моделей. Проверьте API, авторизацию и журнал внешнего сервера.", profile.name);
        record_event(app, state, "network", "error", "catalog_probe_failed", message.clone()).await;
        return Err(message);
    }

    if !profile.server_auto_start {
        return Err(format!(
            "Локальный сервер профиля «{}» остановлен пользователем. Автозапуск отключён в настройках профиля; нажмите «Запустить сервер» в Model Hub, чтобы включить его снова.",
            profile.name
        ));
    }

    let executable = PathBuf::from(profile.server_path.trim());
    let model_file = PathBuf::from(profile.model_path.trim());
    if profile.server_path.trim().is_empty() || !executable.is_file() {
        return Err(format!("Для профиля «{}» выберите существующий llama-server.exe", profile.name));
    }
    if profile.model_path.trim().is_empty() || !model_file.is_file() {
        return Err(format!("Для профиля «{}» выберите существующий файл модели (обычно GGUF)", profile.name));
    }
    let data_dir = crate::app_data_dir(app)?;
    let log_dir = data_dir.join("logs");
    std::fs::create_dir_all(&log_dir).map_err(|e| format!("Не удалось создать журнал llama.cpp: {e}"))?;
    let log_path = log_dir.join(llama_server_log_file_name(&profile.id));
    rotate_server_log_if_needed(&log_path)?;
    let initial_log_bytes = std::fs::metadata(&log_path).map(|metadata| metadata.len()).unwrap_or(0);
    let written_bytes = std::sync::Arc::new(AtomicU64::new(initial_log_bytes.min(SERVER_LOG_FILE_LIMIT_BYTES)));
    let limit_notice_written = std::sync::Arc::new(AtomicBool::new(initial_log_bytes >= SERVER_LOG_FILE_LIMIT_BYTES));
    let log_file = std::fs::OpenOptions::new().create(true).append(true).open(&log_path)
        .map_err(|e| format!("Не удалось открыть журнал llama.cpp: {e}"))?;
    let log_file = std::sync::Arc::new(tokio::sync::Mutex::new(tokio::fs::File::from_std(log_file)));
    // Probe the exact llama-server binary before using optional features. Base flags
    // remain compatible with older builds; advanced flags are passed only if listed
    // in that binary's own --help output.
    let help_text = inspect_llama_help(&executable).await?;
    let optional_args = llama_runtime_options(profile, &help_text)?;
    if !profile.compute_device.trim().is_empty() && !profile.compute_device.eq_ignore_ascii_case("auto") && !help_text.contains("--device") {
        return Err("Выбранная сборка llama.cpp не сообщает поддержку выбора устройства через --device.".into());
    }
    let mut command = Command::new(&executable);
    command.arg("--host").arg(host)
        .arg("--port").arg(port.to_string())
        .arg("-m").arg(&model_file)
        .arg("-c").arg(profile.context_length.max(1).to_string())
        .arg("-ngl").arg(gpu_layers_arg(profile.gpu_layers)?);
    if !profile.compute_device.trim().is_empty() && !profile.compute_device.eq_ignore_ascii_case("auto") {
        command.arg("--device").arg(profile.compute_device.trim());
    }
    command.args(optional_args);
    command
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    // Serialize the final check and spawn. A chat request and a model-list refresh
    // can arrive concurrently; only one of them may create the process.
    let (new_process_pid, spawn_error) = {
        let mut managed = state.managed_llama_servers.lock().await;
        let child_status = managed.get_mut(&profile.id).map(|child| child.try_wait());
        let has_live_child = match child_status {
            Some(Ok(None)) => true,
            Some(Ok(Some(_))) | Some(Err(_)) => {
                managed.remove(&profile.id);
                false
            }
            None => false,
        };
        if has_live_child {
            (None, None)
        } else {
            match command.spawn() {
                Ok(mut child) => {
                    let pid = child.id();
                    if let Some(stdout) = child.stdout.take() {
                        tokio::spawn(drain_sanitized_server_stream(stdout, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stdout"));
                    }
                    if let Some(stderr) = child.stderr.take() {
                        tokio::spawn(drain_sanitized_server_stream(stderr, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stderr"));
                    }
                    managed.insert(profile.id.clone(), child);
                    (pid, None)
                }
                Err(error) => (None, Some(error.to_string())),
            }
        }
    };
    if let Some(error) = spawn_error {
        let message = format!("Не удалось запустить llama-server для профиля «{}»: {error}", profile.name);
        record_event(app, state, "server", "error", "failed", message.clone()).await;
        return Err(message);
    }
    if let Some(pid) = new_process_pid {
        state.managed_llama_profile_ids.lock().await.insert(profile.id.clone());
        state.oom_suspended_profiles.lock().await.remove(&profile.id);
        record_event(app, state, "server", "info", "running", format!(
            "Запущен управляемый llama-server для профиля «{}» (PID {}). Устройство: {}; GPU Layers: {}; Context: {}.",
            profile.name, pid.to_string(),
            if profile.compute_device.trim().is_empty() { "автовыбор" } else { profile.compute_device.trim() },
            profile.gpu_layers, profile.context_length
        )).await;
    }

    // Bound the entire readiness window, not merely each HTTP attempt. Without
    // this deadline, 90 attempts × (2 s request + 500 ms pause) could take
    // more than three minutes despite the user-facing 45-second timeout text.
    let startup_deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(45);
    loop {
        let remaining = startup_deadline.saturating_duration_since(tokio::time::Instant::now());
        if remaining.is_zero() { break; }
        let request_timeout = remaining.min(std::time::Duration::from_secs(2));
        let connect_timeout = remaining.min(std::time::Duration::from_millis(700));
        let probe_result = tokio::time::timeout(
            remaining,
            crate::model_hub::discover_models_with_timeout(profile, connect_timeout, request_timeout),
        ).await;
        if let Ok(Ok(models)) = probe_result {
            // Do not accept a result that became ready only after the absolute
            // startup deadline while the runtime was rescheduled.
            if tokio::time::Instant::now() >= startup_deadline {
                break;
            }
            let probe_status = if models.is_empty() { "catalog_empty" } else { "catalog_available" };
            let probe_level = if models.is_empty() { "warning" } else { "success" };
            record_event(app, state, "network", probe_level, probe_status, format!(
                "Endpoint llama.cpp профиля «{}» прошёл проверку каталога (моделей: {}). Загрузка и генерация остаются отдельными проверками.", profile.name, models.len()
            )).await;
            let is_managed = state.managed_llama_servers.lock().await.contains_key(&profile.id);
            if is_managed {
                let should_watch = state.watched_managed_servers.lock().await.insert(profile.id.clone());
                if should_watch {
                    let server_log_path = log_dir.join(llama_server_log_file_name(&profile.id));
                    watch_managed_llama_server(
                        app.clone(),
                        state.managed_llama_servers.clone(),
                        state.watched_managed_servers.clone(),
                        state.journal_cache.clone(),
                        state.qa_events.clone(),
                        profile.id.clone(),
                        profile.name.clone(),
                        server_log_path,
                    );
                }
            }
            return Ok(());
        }
        let mut managed = state.managed_llama_servers.lock().await;
        let child_status = managed.get_mut(&profile.id).map(|child| child.try_wait());
        match child_status {
            Some(Ok(Some(status))) => {
                managed.remove(&profile.id);
                drop(managed);
                let message = format!("llama-server завершился при запуске (код: {}). Журнал: {}", status, log_dir.join(llama_server_log_file_name(&profile.id)).display());
                record_event(app, state, "server", "error", "failed", format!("Профиль «{}»: {message}", profile.name)).await;
                return Err(message);
            }
            Some(Err(error)) => {
                managed.remove(&profile.id);
                drop(managed);
                let message = format!("Не удалось проверить процесс llama-server: {}", error);
                record_event(app, state, "server", "error", "failed", format!("Профиль «{}»: {message}", profile.name)).await;
                return Err(message);
            }
            _ => {}
        }
        drop(managed);
        let remaining = startup_deadline.saturating_duration_since(tokio::time::Instant::now());
        if remaining.is_zero() { break; }
        tokio::time::sleep(remaining.min(std::time::Duration::from_millis(500))).await;
    }
    let mut managed = state.managed_llama_servers.lock().await;
    if let Some(mut child) = managed.remove(&profile.id) { let _ = child.kill().await; }
    drop(managed);
    let message = format!("llama-server не ответил за 45 секунд. Проверьте модель, порт и журнал: {}", log_dir.join(llama_server_log_file_name(&profile.id)).display());
    record_event(app, state, "server", "error", "failed", format!("Профиль «{}»: {message}", profile.name)).await;
    Err(message)
}


/// Unloads only an ASKOZERO-owned local llama-server after an inference OOM.
/// External endpoints and all training/media workers are deliberately untouched.
pub async fn unload_managed_profile_server_after_oom(
    app: &AppHandle,
    state: &AppState,
    profile: &crate::config::ModelProfile,
) -> Result<bool, String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Ok(false);
    }
    let Ok(base) = url::Url::parse(&profile.base_url) else { return Ok(false); };
    let Some(host) = base.host_str() else { return Ok(false); };
    if !is_loopback_host(host) { return Ok(false); }

    // Only profiles previously spawned by ASKOZERO are eligible. The watcher
    // may already have reaped a process that exited on OOM, so ownership is kept
    // separately from the live Child map until an external endpoint is observed.
    if !state.managed_llama_profile_ids.lock().await.contains(&profile.id) {
        return Ok(false);
    }
    let newly_suspended = state.oom_suspended_profiles.lock().await.insert(profile.id.clone());
    if !newly_suspended {
        // Multiple inference requests can fail with OOM at nearly the same time.
        // The first one owns the shutdown; avoid duplicate kill attempts and journal entries.
        return Ok(true);
    }
    let child = state.managed_llama_servers.lock().await.remove(&profile.id);
    if let Some(mut child) = child {
        if let Err(error) = child.kill().await {
            let still_running = child.try_wait().ok().flatten().is_none();
            if still_running {
                state.oom_suspended_profiles.lock().await.remove(&profile.id);
                state.managed_llama_servers.lock().await.insert(profile.id.clone(), child);
                let message = format!(
                    "Не удалось выгрузить управляемый llama-server профиля «{}» после нехватки памяти: {error}",
                    profile.name
                );
                record_event(app, state, "server", "error", "failed", message.clone()).await;
                return Err(message);
            }
        }
        let _ = child.wait().await;
    }
    record_event(
        app,
        state,
        "server",
        "warning",
        "oom_unloaded",
        format!(
            "Локальный сервер модели «{}» остановлен после ошибки нехватки памяти. Автоперезапуск приостановлен; уменьшите контекст или GPU Layers и явно запустите сервер повторно.",
            profile.name
        ),
    ).await;
    Ok(true)
}

#[derive(Debug, Clone, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ManagedServerStatus {
    pub state: String,
    pub pid: Option<u32>,
}

/// Returns the lifecycle state without ever taking ownership of an external process.
pub async fn managed_profile_server_status(
    profile: &crate::config::ModelProfile,
    state: &AppState,
) -> Result<ManagedServerStatus, String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Ok(ManagedServerStatus { state: "notApplicable".into(), pid: None });
    }
    {
        let mut managed = state.managed_llama_servers.lock().await;
        if let Some(child) = managed.get_mut(&profile.id) {
            match child.try_wait() {
                Ok(None) => return Ok(ManagedServerStatus { state: "runningManaged".into(), pid: child.id() }),
                Ok(Some(_)) | Err(_) => { managed.remove(&profile.id); }
            }
        }
    }
    let external_reachable = crate::model_hub::discover_models_with_timeout(
        profile, std::time::Duration::from_millis(500), std::time::Duration::from_secs(2),
    ).await.is_ok();
    let suspended_after_oom = state.oom_suspended_profiles.lock().await.contains(&profile.id);
    Ok(ManagedServerStatus {
        state: if suspended_after_oom { "stoppedAfterOom" }
            else if external_reachable { "runningExternal" }
            else if !profile.server_auto_start { "stoppedByUser" }
            else { "stopped" }.into(),
        pid: None,
    })
}

/// Starts a local llama-server only when ASKOZERO can safely own the process.
/// A valid already-running external endpoint is reported as external and is never replaced.
pub async fn start_managed_profile_server(
    app: &AppHandle,
    state: &AppState,
    profile: &crate::config::ModelProfile,
) -> Result<ManagedServerStatus, String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Err("Запуск локального сервера доступен только для профиля llama.cpp".into());
    }
    if !profile.server_auto_start {
        return Err("Сначала включите автозапуск сервера кнопкой «Запустить сервер» в Model Hub.".into());
    }
    state.oom_suspended_profiles.lock().await.remove(&profile.id);
    ensure_profile_server(app, state, profile).await?;
    managed_profile_server_status(profile, state).await
}

/// Stops only a process registered in ASKOZERO's managed child-process map.
pub async fn stop_managed_profile_server(
    app: &AppHandle,
    state: &AppState,
    profile: &crate::config::ModelProfile,
) -> Result<ManagedServerStatus, String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Err("Остановка локального сервера доступна только для профиля llama.cpp".into());
    }
    let child = state.managed_llama_servers.lock().await.remove(&profile.id);
    let Some(mut child) = child else {
        state.managed_llama_profile_ids.lock().await.remove(&profile.id);
        state.oom_suspended_profiles.lock().await.remove(&profile.id);
        let status = managed_profile_server_status(profile, state).await?;
        if status.state == "runningExternal" {
            return Err("Endpoint работает, но процесс запущен вне ASKOZERO. Для безопасности приложение не завершает внешние процессы.".into());
        }
        return Ok(status);
    };
    if let Err(error) = child.kill().await {
        let exited = child.try_wait().ok().flatten().is_some();
        if !exited {
            state.managed_llama_servers.lock().await.insert(profile.id.clone(), child);
            return Err(format!("Не удалось остановить управляемый llama-server профиля «{}»: {error}", profile.name));
        }
    }
    let _ = child.wait().await;
    state.managed_llama_profile_ids.lock().await.remove(&profile.id);
    state.oom_suspended_profiles.lock().await.remove(&profile.id);
    record_event(app, state, "server", "info", "stopped", format!(
        "Пользователь остановил управляемый llama-server профиля «{}». Автозапуск для этого профиля приостановлен до явного нажатия «Запустить сервер».", profile.name
    )).await;
    // The existing watcher notices the absent child and unregisters itself. No second monitor is created.
    managed_profile_server_status(profile, state).await
}

/// Restarts only a llama-server process that ASKOZERO itself started.
/// A server launched manually by the user is never killed or modified. `false`
/// means settings were saved but no ASKOZERO-owned process needed restarting.
pub async fn restart_managed_profile_server(app: &AppHandle, state: &AppState, profile: &crate::config::ModelProfile) -> Result<bool, String> {
    if !profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
        return Err("Перезапуск параметров доступен только для профиля llama.cpp".into());
    }

    let is_managed = state.managed_llama_servers.lock().await.contains_key(&profile.id);
    if !is_managed {
        let status = managed_profile_server_status(profile, state).await?;
        let message = if status.state == "runningExternal" {
            "Параметры сохранены. Endpoint запущен внешним процессом; ASKOZERO не меняет его настройки. Перезапустите внешний сервер вручную, чтобы применить изменения."
        } else if status.state == "stoppedByUser" {
            "Параметры сохранены. Сервер оставлен выключенным по вашему выбору; нажмите «Запустить сервер» в Model Hub, когда будете готовы."
        } else {
            "Параметры сохранены. Управляемый сервер сейчас не запущен; новые значения будут использованы при следующем запуске."
        };
        record_event(app, state, "server", "info", "settings_saved", format!("Профиль «{}»: {message}", profile.name)).await;
        return Ok(false);
    }

    // Validate the replacement configuration before touching the currently working
    // child. Saving a broken path or an unsupported launch option must not take the
    // old server offline. `ensure_profile_server` repeats these checks at launch;
    // this preflight is intentionally a safety gate before the destructive step.
    let base = url::Url::parse(&profile.base_url).map_err(|error| format!(
        "Параметры сохранены, но сервер не перезапущен: некорректный адрес endpoint ({error}). Текущий процесс оставлен работающим."
    ))?;
    let is_loopback = crate::endpoint_is_loopback(&base);
    if is_loopback {
        crate::model_hub::normalize_base_url(&profile.base_url).map_err(|error| format!(
            "Параметры сохранены, но адрес endpoint нельзя нормализовать: {error}. Текущий процесс оставлен работающим."
        ))?;
        let executable = PathBuf::from(profile.server_path.trim());
        if profile.server_path.trim().is_empty() || !executable.is_file() {
            return Err(format!(
                "Параметры сохранены, но сервер не перезапущен: файл llama-server.exe не найден по указанному пути. Текущий процесс оставлен работающим. Профиль: «{}».",
                profile.name
            ));
        }
        let model_file = PathBuf::from(profile.model_path.trim());
        if profile.model_path.trim().is_empty() || !model_file.is_file() {
            return Err(format!(
                "Параметры сохранены, но сервер не перезапущен: файл модели не найден по указанному пути. Текущий процесс оставлен работающим. Профиль: «{}».",
                profile.name
            ));
        }
        gpu_layers_arg(profile.gpu_layers).map_err(|error| format!(
            "Параметры сохранены, но новый запуск не прошёл предварительную проверку: {error} Текущий сервер оставлен работающим."
        ))?;
        let help_text = inspect_llama_help(&executable).await.map_err(|error| format!(
            "Параметры сохранены, но не удалось проверить выбранный llama-server: {error} Текущий сервер оставлен работающим."
        ))?;
        llama_runtime_options(profile, &help_text).map_err(|error| format!(
            "Параметры сохранены, но выбранный llama-server не поддерживает конфигурацию: {error} Текущий сервер оставлен работающим."
        ))?;
        if !profile.compute_device.trim().is_empty()
            && !profile.compute_device.eq_ignore_ascii_case("auto")
            && !help_text.contains("--device")
        {
            return Err(
                "Параметры сохранены, но выбранная сборка llama.cpp не поддерживает --device. Текущий сервер оставлен работающим.".into()
            );
        }
    }

    let mut managed = state.managed_llama_servers.lock().await;
    let Some(mut child) = managed.remove(&profile.id) else {
        drop(managed);
        return Ok(false);
    };
    if let Err(error) = child.kill().await {
        let exited = child.try_wait().ok().flatten().is_some();
        if !exited {
            managed.insert(profile.id.clone(), child);
            drop(managed);
            let message = format!("Не удалось остановить управляемый llama-server профиля «{}»: {error}", profile.name);
            record_event(app, state, "server", "error", "failed", message.clone()).await;
            return Err(message);
        }
    }
    let _ = child.wait().await;
    drop(managed);
    record_event(app, state, "server", "info", "stopped", format!(
        "Остановлен управляемый llama-server профиля «{}» перед применением сохранённых параметров.", profile.name
    )).await;
    if !is_loopback {
        state.managed_llama_profile_ids.lock().await.remove(&profile.id);
        state.oom_suspended_profiles.lock().await.remove(&profile.id);
        record_event(app, state, "server", "info", "external_endpoint_selected", format!(
            "Профиль «{}» переключён на внешний endpoint. Прежний управляемый локальный сервер остановлен; внешний процесс не затрагивался.", profile.name
        )).await;
        return Ok(false);
    }
    tokio::time::sleep(std::time::Duration::from_millis(300)).await;
    ensure_profile_server(app, state, profile).await.map_err(|error| format!(
        "Старый сервер остановлен, но новый llama-server профиля «{}» не удалось запустить: {error}", profile.name
    ))?;
    Ok(true)
}


pub async fn start_training(app: AppHandle, state: &AppState, request: TrainingRequest) -> Result<String, String> {
    if request.settings.base_model.trim().is_empty() { return Err("Укажите базовую модель".into()); }
    if request.settings.method.trim().is_empty() { return Err("Выберите метод обучения".into()); }
    let workspace = resolve_workspace(&app, &request.workspace_dir)?;
    let mut args = vec!["train".to_string(), "--workspace".into(), workspace.to_string_lossy().to_string(),
        "--base-model".into(), request.settings.base_model.clone(), "--method".into(), request.settings.method.clone(),
        "--optimizer".into(), request.settings.optimizer.clone(), "--epochs".into(), request.settings.epochs.max(1).to_string(), "--max-seq-len".into(), request.settings.max_seq_len.max(1).to_string(),
        "--batch-size".into(), request.settings.batch_size.max(1).to_string(), "--grad-accum".into(), request.settings.grad_accum.max(1).to_string(),
        "--learning-rate".into(), request.settings.learning_rate.to_string(), "--min-samples".into(), request.settings.min_samples.to_string(),
        "--val-ratio".into(), request.settings.val_ratio.clamp(0.0, 1.0).to_string(), "--seed".into(), request.settings.seed.to_string(),
        "--training-python".into(), request.settings.training_python.clone(),
        "--dataset-path".into(), request.settings.dataset_path.clone(),
        "--display-name".into(), request.settings.display_name.clone(),
        "--device".into(), request.settings.device.clone(),
        "--cpu-threads".into(), request.settings.cpu_threads.to_string(),
        "--gpu-memory-fraction".into(), request.settings.gpu_memory_fraction.clamp(0.1, 1.0).to_string()];
    if !request.settings.resume_checkpoint.trim().is_empty() { args.extend(["--resume-checkpoint".into(), request.settings.resume_checkpoint.clone()]); }
    if request.settings.cpu { args.push("--cpu".into()); }
    if !request.settings.gradient_checkpointing { args.push("--no-gradient-checkpointing".into()); }
    if !request.settings.pipeline_path.trim().is_empty() { args.extend(["--pipeline".into(), request.settings.pipeline_path.clone()]); }
    start_worker_task(app, state, "training", &request.python_executable, args, workspace).await
}

pub async fn start_image_generation(app: AppHandle, state: &AppState, request: ImageGenerationRequest) -> Result<String, String> {
    if request.prompt.trim().is_empty() { return Err("Введите описание изображения".into()); }
    if request.width == 0 || request.height == 0 { return Err("Ширина и высота должны быть больше нуля".into()); }
    if !matches!(request.mode.as_str(), "generate" | "edit" | "reference") { return Err("Недопустимый режим генерации".into()); }
    if request.mode != "generate" && request.source_image.trim().is_empty() { return Err("Для редактирования и референса выберите исходное изображение".into()); }
    let workspace = resolve_workspace(&app, &request.workspace_dir)?;
    let settings = request.settings;
    let output_dir = if settings.output_dir.trim().is_empty() { workspace.join("Images") } else {
        let path = PathBuf::from(settings.output_dir.trim());
        if path.is_absolute() { path } else { workspace.join(path) }
    };
    let mut args = vec!["generate".into(), "--task-id".into(), Uuid::new_v4().to_string(), "--workspace".into(), workspace.to_string_lossy().to_string(),
        "--output-dir".into(), output_dir.to_string_lossy().to_string(), "--prompt".into(), request.prompt.clone(), "--mode".into(), request.mode.clone(),
        "--width".into(), request.width.to_string(), "--height".into(), request.height.to_string(), "--count".into(), request.count.max(1).to_string(),
        "--strength".into(), request.strength.clamp(0.05,0.99).to_string(), "--seed".into(), request.seed.to_string(), "--style".into(), request.style.clone(),
        "--steps".into(), settings.steps.max(1).to_string(), "--cfg-scale".into(), settings.cfg_scale.max(0.0).to_string(),
        "--engine-path".into(), settings.engine_path.clone(), "--model-path".into(), settings.model_path.clone(),
        "--clip-path".into(), settings.clip_path.clone(), "--text-encoder-path".into(), settings.text_encoder_path.clone(), "--vae-path".into(), settings.vae_path.clone(),
        "--negative-prompt".into(), settings.negative_prompt.clone(), "--cpu-threads".into(), settings.cpu_threads.to_string(),
        "--vram-budget-gb".into(), settings.vram_budget_gb.clamp(0.0, 64.0).to_string(),
        "--ram-limit-gb".into(), settings.ram_limit_gb.clamp(0.0, 256.0).to_string()];
    if !request.source_image.trim().is_empty() { args.extend(["--source-image".into(), request.source_image]); }
    // Media generation uses the same small gate as local GPU chat inference. It
    // queues behind an active local request, then temporarily unloads only local
    // llama-server children owned by ASKOZERO. Remote chat bypasses the gate.
    let gpu_guard = state.gpu_runtime_gate.clone().lock_owned().await;
    let config = state.config.read().await.clone();
    if let Err(error) = suspend_managed_gpu_servers_for_media(&app, state, &config.profiles).await {
        return Err(crate::error::command_error_with_detail(crate::error::AppErrorCode::ProcessFailed, &error));
    }
    // Backend-neutral policy: Auto lets the selected engine decide. An explicit
    // backend is forwarded only as a user request; the Python adapter verifies it
    // against that exact binary before adding any CLI option.
    let mut compute_backend = crate::compute_backends::normalize_backend_id(&settings.compute_backend)?;
    // Preserve a legacy explicit useVulkan=true preference only when the new
    // backend setting is absent/Auto. New configurations default to Auto.
    if compute_backend == "auto" && settings.use_vulkan {
        compute_backend = "vulkan";
    }
    args.extend(["--compute-backend".into(), compute_backend.into()]);
    if !settings.vae_tiling { args.push("--no-vae-tiling".into()); }
    if !settings.clip_on_cpu { args.push("--no-clip-cpu".into()); }
    if !settings.vae_on_cpu { args.push("--no-vae-cpu".into()); }
    if settings.flash_attn { args.push("--flash-attn".into()); }
    start_worker_task_with_gpu_guard(app, state, "image_generation", &request.python_executable, args, workspace, Some(gpu_guard)).await
}


pub async fn start_video_generation(app: AppHandle, state: &AppState, request: VideoGenerationRequest) -> Result<String, String> {
    if request.prompt.trim().is_empty() { return Err("Введите описание видео".into()); }
    if !matches!(request.mode.as_str(), "generate" | "edit" | "reference") { return Err("Недопустимый режим генерации видео".into()); }
    if !request.settings.provider_id.eq_ignore_ascii_case("workflow_api") {
        return Err("Для текущего видеоадаптера поддерживается workflow server API. Другие провайдеры можно добавить через совместимый адаптер.".into());
    }
    if request.mode != "generate" && request.source_image.trim().is_empty() && request.source_video.trim().is_empty() {
        return Err("Для редактирования или референса выберите исходное изображение либо видео".into());
    }
    if !request.source_image.trim().is_empty() && !request.source_video.trim().is_empty() {
        return Err("Выберите один исходник: изображение или видео, не оба одновременно".into());
    }
    let base = url::Url::parse(request.settings.base_url.trim()).map_err(|e| format!("Некорректный URL workflow server: {e}"))?;
    if !matches!(base.scheme(), "http" | "https") || base.host_str().is_none() {
        return Err("URL видео-сервера должен использовать HTTP или HTTPS".into());
    }
    let host = base.host_str().unwrap_or_default();
    let local_host = host.eq_ignore_ascii_case("localhost")
        || host.to_ascii_lowercase().ends_with(".localhost")
        || host.parse::<std::net::IpAddr>().map(|ip| ip.is_loopback()).unwrap_or(false);
    if base.scheme() == "http" && !local_host && !request.settings.allow_insecure_http {
        return Err("Удалённый workflow server endpoint должен использовать HTTPS. HTTP можно разрешить отдельно в настройках, осознавая, что соединение не шифруется.".into());
    }
    // Own the selected path before moving request.settings into `settings` below.
    let workflow_path = match request.mode.as_str() {
        "generate" => request.settings.workflow_generate_path.trim().to_owned(),
        "edit" => request.settings.workflow_edit_path.trim().to_owned(),
        _ => request.settings.workflow_reference_path.trim().to_owned(),
    };
    if workflow_path.is_empty() || !Path::new(&workflow_path).is_file() {
        return Err("Выберите существующий workflow server API workflow для выбранного режима".into());
    }
    if !request.source_image.trim().is_empty() && !Path::new(request.source_image.trim()).is_file() {
        return Err("Исходное изображение не найдено".into());
    }
    if !request.source_video.trim().is_empty() {
        let source = Path::new(request.source_video.trim());
        if !source.is_file() { return Err("Исходный видеофайл не найден".into()); }
        let ext = source.extension().and_then(|v| v.to_str()).unwrap_or_default().to_ascii_lowercase();
        if !["mp4", "webm", "mov", "mkv", "avi", "gif"].contains(&ext.as_str()) {
            return Err("Поддерживаются исходные видео MP4, WebM, MOV, MKV, AVI и GIF".into());
        }
    }
    let workspace = resolve_workspace(&app, &request.workspace_dir)?;
    let settings = request.settings;
    let output_dir = if settings.output_dir.trim().is_empty() { workspace.join("Videos") } else {
        let path = PathBuf::from(settings.output_dir.trim());
        if path.is_absolute() { path } else { workspace.join(path) }
    };
    std::fs::create_dir_all(&output_dir).map_err(|e| format!("Не удалось создать папку видео: {e}"))?;
    let task_id = Uuid::new_v4().to_string();
    let mut args = vec!["video".into(), "--task-id".into(), task_id.clone(),
        "--base-url".into(), settings.base_url, "--api-key-env".into(), settings.api_key_env,
        "--workflow".into(), workflow_path, "--output-dir".into(), output_dir.to_string_lossy().to_string(),
        "--prompt".into(), request.prompt, "--mode".into(), request.mode,
        "--width".into(), settings.width.max(1).to_string(), "--height".into(), settings.height.max(1).to_string(),
        "--frames".into(), settings.frames.max(1).to_string(), "--fps".into(), settings.fps.max(1).to_string(),
        "--steps".into(), settings.steps.max(1).to_string(), "--seed".into(), settings.seed.to_string(),
        "--negative-prompt".into(), settings.negative_prompt];
    if !request.source_image.trim().is_empty() { args.extend(["--source-image".into(), request.source_image]); }
    if !request.source_video.trim().is_empty() { args.extend(["--source-video".into(), request.source_video]); }
    if local_host {
        start_local_gpu_workflow_task(app, state, "video_generation", &request.python_executable, args, workspace).await
    } else {
        start_worker_task(app, state, "video_generation", &request.python_executable, args, workspace).await
    }
}

fn validate_audio_input_file(value: &str, label: &str) -> Result<String, String> {
    let raw = value.trim();
    if raw.is_empty() {
        return Err(format!("Не выбран файл: {label}"));
    }
    let path = PathBuf::from(raw);
    let metadata = std::fs::metadata(&path)
        .map_err(|error| format!("Не удалось прочитать {label} '{}': {error}", path.display()))?;
    if !metadata.is_file() {
        return Err(format!("{label} должен быть обычным файлом: {}", path.display()));
    }
    if metadata.len() > 1024 * 1024 * 1024 {
        return Err(format!("Файл {label} превышает безопасный предел 1 ГБ"));
    }
    let extension = path.extension().and_then(|value| value.to_str()).unwrap_or_default().to_ascii_lowercase();
    if !["wav", "mp3", "flac", "ogg", "opus", "m4a", "aac"].contains(&extension.as_str()) {
        return Err(format!("Неподдерживаемое расширение файла {label}: .{extension}"));
    }
    let canonical = path.canonicalize().map_err(|error| format!("Не удалось определить путь {label}: {error}"))?;
    Ok(canonical.to_string_lossy().to_string())
}

pub async fn start_audio_generation(app: AppHandle, state: &AppState, request: AudioGenerationRequest) -> Result<String, String> {
    if request.prompt.trim().is_empty() { return Err("Опишите музыку или аудио, которое нужно создать".into()); }
    let provider = request.settings.provider_id.trim().to_ascii_lowercase();
    if provider != "workflow_api" && provider != "ace_step_api" {
        return Err("Неизвестный аудиоадаптер. Выберите ACE-Step 1.5 или workflow server API".into());
    }
    let base = url::Url::parse(request.settings.base_url.trim()).map_err(|e| format!("Некорректный URL аудио-сервера: {e}"))?;
    if !matches!(base.scheme(), "http" | "https") || base.host_str().is_none() { return Err("URL аудио-сервера должен использовать HTTP или HTTPS".into()); }
    let host = base.host_str().unwrap_or_default();
    let local = host.eq_ignore_ascii_case("localhost") || host.to_ascii_lowercase().ends_with(".localhost") || host.parse::<std::net::IpAddr>().map(|ip| ip.is_loopback()).unwrap_or(false);
    if base.scheme() == "http" && !local && !request.settings.allow_insecure_http { return Err("Удалённый аудио endpoint должен использовать HTTPS. HTTP можно разрешить отдельно в параметрах.".into()); }

    let workspace = resolve_workspace(&app, &request.workspace_dir)?;
    let output = if request.settings.output_dir.trim().is_empty() { workspace.join("Audio") } else {
        let path = PathBuf::from(request.settings.output_dir.trim());
        if path.is_absolute() { path } else { workspace.join(path) }
    };
    std::fs::create_dir_all(&output).map_err(|e| format!("Не удалось создать папку аудио: {e}"))?;
    let task_id = Uuid::new_v4().to_string();
    let mut args = vec![
        "audio".into(), "--task-id".into(), task_id.clone(),
        "--base-url".into(), request.settings.base_url.clone(),
        "--api-key-env".into(), request.settings.api_key_env.clone(),
        "--output-dir".into(), output.to_string_lossy().to_string(),
        "--prompt".into(), request.prompt.clone(),
        "--duration".into(), request.duration.clamp(10, 600).to_string(),
        "--provider".into(), provider.clone(),
    ];

    if provider == "workflow_api" {
        let workflow = request.settings.workflow_path.trim();
        if workflow.is_empty() || !Path::new(workflow).is_file() { return Err("Выберите существующий workflow server API workflow с аудиовыходом".into()); }
        args.extend(["--workflow".into(), workflow.to_string()]);
    } else {
        let task_type = request.task_type.trim().to_ascii_lowercase();
        let allowed_tasks = ["text2music", "cover", "repaint", "lego", "extract", "complete"];
        if !allowed_tasks.contains(&task_type.as_str()) { return Err(format!("Неподдерживаемый тип ACE-Step: {task_type}")); }
        if request.bpm != 0 && !(30..=300).contains(&request.bpm) { return Err("Темп BPM должен находиться в диапазоне 30–300".into()); }
        if request.repainting_start < 0.0 || !request.repainting_start.is_finite() || !request.repainting_end.is_finite() {
            return Err("Некорректные границы области редактирования аудио".into());
        }
        if task_type == "repaint" && request.repainting_end != -1.0 && request.repainting_end <= request.repainting_start {
            return Err("Конец области редактирования должен быть позже начала".into());
        }
        if !request.cover_strength.is_finite() {
            return Err("Сила сохранения исходного аудио должна быть конечным числом от 0 до 1".into());
        }
        let audio_format = request.audio_format.trim().to_ascii_lowercase();
        if !["wav", "wav32", "mp3", "flac", "opus", "aac"].contains(&audio_format.as_str()) {
            return Err(format!("Неподдерживаемый формат аудио: {audio_format}"));
        }
        args.extend(["--task-type".into(), task_type.clone(), "--lyrics".into(), request.lyrics.clone(),
            "--audio-format".into(), audio_format, "--inference-steps".into(), request.inference_steps.clamp(1, 200).to_string(),
            "--repainting-start".into(), request.repainting_start.to_string(), "--repainting-end".into(), request.repainting_end.to_string(),
            "--cover-strength".into(), request.cover_strength.clamp(0.0, 1.0).to_string()]);
        if !request.settings.model.trim().is_empty() { args.extend(["--model".into(), request.settings.model.trim().to_string()]); }
        if request.bpm > 0 { args.extend(["--bpm".into(), request.bpm.to_string()]); }
        if request.thinking { args.push("--thinking".into()); }
        let track_classes = request.track_classes.iter()
            .map(|value| value.trim())
            .filter(|value| !value.is_empty())
            .map(str::to_string)
            .collect::<Vec<_>>();
        if !request.track_name.trim().is_empty() {
            args.extend(["--track-name".into(), request.track_name.trim().to_string()]);
        }
        if !track_classes.is_empty() {
            args.extend(["--track-classes".into(), track_classes.join(",")]);
        }
        if matches!(task_type.as_str(), "extract" | "lego") && request.track_name.trim().is_empty() {
            return Err("Для операции необходимо указать название дорожки или инструмента (например, vocals, drums, guitar).".into());
        }
        if task_type == "complete" && track_classes.is_empty() {
            return Err("Для достраивания аудио выберите хотя бы одну дорожку или инструмент.".into());
        }
        if !request.source_audio_path.trim().is_empty() {
            let path = validate_audio_input_file(&request.source_audio_path, "исходный аудиофайл")?;
            args.extend(["--source-audio".into(), path]);
        } else if task_type != "text2music" {
            return Err("Для выбранной операции необходимо указать исходный аудиофайл".into());
        }
        if !request.reference_audio_path.trim().is_empty() {
            let path = validate_audio_input_file(&request.reference_audio_path, "референсный аудиофайл")?;
            args.extend(["--reference-audio".into(), path]);
        }
    }

    if provider == "ace_step_api" && local {
        // Reserve the local GPU for the full audio task. Stop only ASKOZERO-owned
        // local llama servers; do not stop the ACE-Step process that will handle this job.
        let gpu_guard = state.gpu_runtime_gate.clone().lock_owned().await;
        let config = state.config.read().await.clone();
        suspend_managed_llama_servers_for_media(&app, state, &config.profiles).await?;
        let needs_lm = request.thinking && matches!(request.task_type.trim().to_ascii_lowercase().as_str(), "text2music" | "lego" | "complete");
        ensure_managed_ace_step_server(&app, state, &request.settings, &base, needs_lm).await?;
        start_worker_task_with_gpu_guard(app, state, "audio_generation", &request.python_executable, args, workspace, Some(gpu_guard)).await
    } else if local {
        start_local_gpu_workflow_task(app, state, "audio_generation", &request.python_executable, args, workspace).await
    } else {
        start_worker_task(app, state, "audio_generation", &request.python_executable, args, workspace).await
    }
}

#[cfg(windows)]
async fn terminate_worker_tree_fallback(pid: u32) -> Result<(), String> {
    let pid_text = pid.to_string();
    let output = Command::new("taskkill")
        .args(["/PID", pid_text.as_str(), "/T", "/F"])
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .kill_on_drop(true)
        .output().await
        .map_err(|error| format!("Could not start taskkill for Worker PID {pid}: {error}"))?;
    if output.status.success() {
        return Ok(());
    }
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_string();
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
    Err(format!("taskkill /T /F for PID {pid} exited with {:?}: {} {}", output.status.code(), stdout, stderr).trim().to_string())
}

pub async fn stop_task(state: &AppState, task_id: &str) -> Result<bool, String> {
    let control = state.cancel_tokens.lock().await.remove(task_id);
    if let Some(control) = control {
        // The task monitor owns the cancellation branch and terminates the
        // Job Object (or taskkill fallback) before awaiting the Worker exit.
        // Dropping this control also closes our Job Object reference; the
        // monitor keeps another reference until it has finalized task status.
        let _ = control.cancel.send(());
        #[cfg(not(windows))]
        if let Some(pid) = control.pid {
            let _ = Command::new("kill").arg("-TERM").arg(pid.to_string()).status().await;
        }
        Ok(true)
    } else {
        Ok(false)
    }
}

pub fn list_journal(app: &AppHandle) -> Vec<JournalEntry> { load_journal(app) }

/// Removes only the process-journal JSONL files and clears the in-memory journal.
/// Model server logs, chat history, task outputs and training data are not touched.
pub async fn clear_process_journal(app: &AppHandle, state: &AppState) -> Result<usize, String> {
    // Keep the cache lock inside the blocking operation. If the Tauri command is
    // cancelled, no later journal refresh can publish data while a clear is active.
    let app = app.clone();
    let mut journal_cache = state.journal_cache.clone().lock_owned().await;
    tokio::task::spawn_blocking(move || {
        let _guard = JOURNAL_FILE_LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let data_dir = crate::app_data_dir(&app)
            .map_err(|error| format!("Не удалось определить папку журнала: {error}"))?;
        let log_dir = data_dir.join("logs");
        let log_dir = crate::protector::existing_directory_without_symlink(&log_dir, "журнала")?;
        let mut removed = 0usize;

        if let Some(log_dir) = log_dir {
            match std::fs::read_dir(&log_dir) {
                Ok(entries) => {
                    for entry in entries {
                        let entry = entry.map_err(|error| format!("Не удалось прочитать папку журнала: {error}"))?;
                        let file_type = entry.file_type().map_err(|error| format!("Не удалось проверить файл журнала: {error}"))?;
                        if !file_type.is_file() { continue; }
                        let name = entry.file_name();
                        let name = name.to_string_lossy();
                        let is_process_journal = name == "processes.jsonl"
                            || (name.starts_with("processes-") && name.ends_with(".jsonl"));
                        if is_process_journal {
                            std::fs::remove_file(entry.path())
                                .map_err(|error| format!("Не удалось удалить {}: {error}", entry.path().display()))?;
                            removed += 1;
                        }
                    }
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(error) => return Err(format!("Не удалось открыть папку журнала: {error}")),
            }
        }

        journal_cache.clear();
        Ok(removed)
    }).await.map_err(|error| format!("Не удалось завершить очистку журнала: {error}"))?
}


#[cfg(test)]
mod runtime_coordinator_profile_tests {
    use super::profile_uses_local_gpu;
    use crate::config::ModelProfile;

    fn profile(provider: &str, base_url: &str) -> ModelProfile {
        let mut value = ModelProfile::default();
        value.provider_id = provider.into();
        value.base_url = base_url.into();
        value.gpu_layers = -1;
        value.compute_device = "auto".into();
        value
    }

    #[test]
    fn coordinator_identifies_local_llama_gpu_profiles() {
        assert!(profile_uses_local_gpu(&profile("llama_cpp", "http://127.0.0.1:9931/v1")));
        assert!(profile_uses_local_gpu(&profile("llama_cpp", "http://localhost:9931/v1")));
        assert!(profile_uses_local_gpu(&profile("ollama", "http://127.0.0.1:11434/v1")));
    }

    #[test]
    fn coordinator_does_not_gate_remote_or_cpu_only_profiles() {
        assert!(!profile_uses_local_gpu(&profile("llama_cpp", "https://api.example.invalid/v1")));
        let mut cpu = profile("llama_cpp", "http://127.0.0.1:9931/v1");
        cpu.compute_device = "cpu".into();
        assert!(!profile_uses_local_gpu(&cpu));
        let mut no_gpu_layers = profile("llama_cpp", "http://127.0.0.1:9931/v1");
        no_gpu_layers.gpu_layers = 0;
        assert!(!profile_uses_local_gpu(&no_gpu_layers));
    }
}

#[cfg(test)]
mod llama_runtime_option_tests {
    use super::{gpu_layers_arg, is_loopback_host, should_block_auto_restart_after_oom, llama_runtime_options, read_process_pipe_capped, llama_server_log_file_name};
    use crate::config::ModelProfile;

    #[test]
    fn loopback_detection_accepts_only_local_hosts() {
        assert!(is_loopback_host("localhost"));
        assert!(is_loopback_host("LOCALHOST"));
        assert!(is_loopback_host("audio.localhost"));
        assert!(is_loopback_host("127.0.0.1"));
        assert!(is_loopback_host("[::1]"));
        assert!(!is_loopback_host("192.168.1.10"));
        assert!(!is_loopback_host("example.invalid"));
        assert!(!is_loopback_host("localhost.example.invalid"));
    }

    #[test]
    fn oom_suspension_requires_explicit_restart_before_any_new_inference() {
        assert!(should_block_auto_restart_after_oom(true));
        assert!(!should_block_auto_restart_after_oom(false));
    }

    #[test]
    fn profile_id_cannot_escape_the_server_log_directory() {
        for profile_id in ["../../outside", r"..\..\outside", "nested/path", "nested\\path"] {
            let file_name = llama_server_log_file_name(profile_id);
            assert!(file_name.starts_with("llama-"));
            assert!(file_name.ends_with(".log"));
            assert!(!file_name.contains('/') && !file_name.contains('\\'));
            assert!(!file_name.contains(".."));
        }
    }

    #[test]
    fn server_log_filename_is_stable_and_distinguishes_profile_ids() {
        let first = llama_server_log_file_name("profile-123");
        assert_eq!(first, llama_server_log_file_name("profile-123"));
        assert_ne!(first, llama_server_log_file_name("profile-124"));
    }

    #[tokio::test]
    async fn process_output_is_capped_and_reports_overflow() {
        let input = std::io::Cursor::new(b"0123456789".to_vec());
        let (retained, exceeded) = read_process_pipe_capped(input, 4, "stdout").await.expect("read help output");
        assert_eq!(retained, b"0123");
        assert!(exceeded);
    }

    #[tokio::test]
    async fn process_output_accepts_exact_limit() {
        let input = std::io::Cursor::new(b"help".to_vec());
        let (retained, exceeded) = read_process_pipe_capped(input, 4, "stdout").await.expect("read help output");
        assert_eq!(retained, b"help");
        assert!(!exceeded);
    }

    #[test]
    fn gpu_layers_supports_explicit_auto_without_changing_legacy_zero() {
        assert_eq!(gpu_layers_arg(-1).expect("auto"), "auto");
        assert_eq!(gpu_layers_arg(0).expect("cpu-only"), "0");
        assert_eq!(gpu_layers_arg(32).expect("explicit count"), "32");
        assert!(gpu_layers_arg(-2).is_err());
    }

    #[test]
    fn defaults_do_not_require_optional_cli_flags() {
        let profile = ModelProfile::default();
        let args = llama_runtime_options(&profile, "basic llama-server help").expect("default options should be safe");
        assert!(args.is_empty());
    }

    #[test]
    fn configured_model_alias_is_used_only_when_the_server_supports_it() {
        let mut profile = ModelProfile::default();
        profile.model = "qwen3-8b-q5-k-m".into();
        let args = llama_runtime_options(&profile, "--alias MODEL").expect("alias supported");
        assert!(args.windows(2).any(|pair| pair[0] == "--alias" && pair[1] == "qwen3-8b-q5-k-m"));
        let fallback = llama_runtime_options(&profile, "basic llama-server help").expect("unsupported alias is optional");
        assert!(!fallback.iter().any(|arg| arg == "--alias"));
    }

    #[test]
    fn kv_cache_and_flash_attention_use_only_advertised_flags() {
        let mut profile = ModelProfile::default();
        profile.flash_attention = "on".into();
        profile.kv_cache_type_k = "q8_0".into();
        profile.kv_cache_type_v = "q8_0".into();
        let help = "--flash-attn [on|off|auto] --cache-type-k TYPE --cache-type-v TYPE";
        let args = llama_runtime_options(&profile, help).expect("flags supported");
        assert!(args.windows(2).any(|pair| pair[0] == "--flash-attn" && pair[1] == "on"));
        assert!(args.windows(2).any(|pair| pair[0] == "--cache-type-k" && pair[1] == "q8_0"));
        assert!(args.windows(2).any(|pair| pair[0] == "--cache-type-v" && pair[1] == "q8_0"));
    }

    #[test]
    fn adaptive_fit_is_passed_only_when_supported() {
        let mut profile = ModelProfile::default();
        profile.fit_mode = "on".into();
        let args = llama_runtime_options(&profile, "--fit [on|off]").expect("fit flag supported");
        assert!(args.windows(2).any(|pair| pair[0] == "--fit" && pair[1] == "on"));
        assert!(llama_runtime_options(&profile, "basic help").is_err());
    }

    #[test]
    fn unsupported_requested_feature_is_reported_instead_of_ignored() {
        let mut profile = ModelProfile::default();
        profile.load_mode = "mmap".into();
        let error = llama_runtime_options(&profile, "basic help").expect_err("unsupported option must fail visibly");
        assert!(error.contains("режима загрузки"));
    }

    #[test]
    fn invalid_runtime_values_are_rejected_before_process_launch() {
        let mut profile = ModelProfile::default();
        profile.kv_cache_type_k = "not-a-real-quant".into();
        assert!(llama_runtime_options(&profile, "--cache-type-k TYPE").is_err());
        profile.kv_cache_type_k = "f16".into();
        profile.fit_mode = "maybe".into();
        assert!(llama_runtime_options(&profile, "--fit [on|off]").is_err());
    }

    #[test]
    fn moe_options_are_mutually_exclusive_and_capability_checked() {
        let mut profile = ModelProfile::default();
        profile.cpu_moe = true;
        profile.cpu_moe_layers = 4;
        assert!(llama_runtime_options(&profile, "--cpu-moe --n-cpu-moe N").is_err());
        profile.cpu_moe_layers = 0;
        assert!(llama_runtime_options(&profile, "basic help").is_err());
        let args = llama_runtime_options(&profile, "--cpu-moe --moe-cache-mib N").expect("supported MoE flags");
        assert!(args.iter().any(|arg| arg == "--cpu-moe"));
    }

    #[test]
    fn gguf_lora_adapter_is_applied_only_when_server_advertises_support() {
        let path = std::env::temp_dir().join(format!("asko-test-{}.gguf", std::process::id()));
        std::fs::write(&path, b"test adapter").expect("create adapter fixture");
        let mut profile = ModelProfile::default();
        let path_text = path.to_string_lossy().to_string();
        profile.lora_adapter_path = path_text.clone();
        let args = llama_runtime_options(&profile, "--lora FNAME --lora-scaled FNAME SCALE").expect("supported LoRA");
        assert!(args.windows(2).any(|pair| pair[0] == "--lora" && pair[1] == path_text));
        profile.lora_adapter_scale = 0.75;
        let args = llama_runtime_options(&profile, "--lora-scaled FNAME SCALE").expect("scaled LoRA");
        assert!(args.windows(3).any(|items| items[0] == "--lora-scaled" && items[1] == path_text && items[2] == "0.75"));
        assert!(llama_runtime_options(&profile, "basic help").is_err());
        let _ = std::fs::remove_file(path);
    }

    #[test]
    fn peft_safetensors_adapter_is_not_silently_passed_to_llama_cpp() {
        let path = std::env::temp_dir().join(format!("asko-test-{}.safetensors", std::process::id()));
        std::fs::write(&path, b"test adapter").expect("create adapter fixture");
        let mut profile = ModelProfile::default();
        profile.lora_adapter_path = path.to_string_lossy().to_string();
        let error = llama_runtime_options(&profile, "--lora FNAME").expect_err("PEFT adapter must be rejected");
        assert!(error.contains("PEFT SafeTensors"));
        let _ = std::fs::remove_file(path);
    }
}

#[cfg(test)]
mod diagnostic_payload_tests {
    use super::{llama_runtime_options, sanitize_worker_payload, AtomicBool, AtomicU64, Ordering, Uuid};
    use crate::config::JournalEntry;
    use serde_json::json;

    #[test]
    fn worker_event_payload_redacts_credentials_recursively() {
        let mut payload = json!({
            "type": "error",
            "message": "Request failed; Authorization: Bearer super-secret-token",
            "details": {
                "url": "https://user:password@example.invalid/api?api_key=secret-value",
                "headers": ["Cookie: session_id=private-session", "ordinary diagnostic"]
            }
        });

        sanitize_worker_payload(&mut payload);
        let serialized = payload.to_string();
        for secret in [
            "super-secret-token", "user:password", "secret-value", "private-session",
        ] {
            assert!(!serialized.contains(secret), "secret leaked: {secret}");
        }
        assert!(serialized.contains("ordinary diagnostic"));
        assert_eq!(payload["type"], "error");
    }

    #[test]
    fn historical_journal_entries_are_sanitized_when_loaded() {
        let entry = crate::config::JournalEntry {
            id: "1".into(), timestamp: "now".into(), task_id: "task".into(),
            task_type: "network".into(), level: "error".into(), status: "failed".into(),
            message: "Request failed: https://user:password@example.test/?api_key=old-secret".into(),
            error_code: None,
            message_key: None, message_value_a: None, message_value_b: None,
            progress: None,
        };
        let safe = super::sanitize_loaded_journal_entry(entry);
        assert!(!safe.message.contains("password"));
        assert!(!safe.message.contains("old-secret"));
        assert!(safe.message.contains("Request failed"));
    }

    #[test]
    fn journal_records_without_worker_message_fields_remain_compatible() {
        let old = serde_json::json!({
            "id":"legacy", "timestamp":"2026-01-01T00:00:00Z", "taskId":"task",
            "taskType":"network", "level":"info", "status":"completed",
            "message":"legacy record", "progress":null
        });
        let parsed: JournalEntry = serde_json::from_value(old).unwrap();
        assert_eq!(parsed.message, "legacy record");
        assert!(parsed.message_key.is_none());
        assert!(parsed.message_value_a.is_none());
        assert!(parsed.message_value_b.is_none());
    }

    #[test]
    fn loaded_journal_rejects_unknown_worker_message_keys_and_bounds_values() {
        let mut entry = JournalEntry {
            id: "legacy".into(), timestamp: "now".into(), task_id: "task".into(),
            task_type: "training".into(), level: "info".into(), status: "running".into(),
            message: "worker event".into(), error_code: None,
            message_key: Some("../untrusted".into()), message_value_a: Some(u64::MAX), message_value_b: Some(12), progress: None,
        };
        entry = super::sanitize_loaded_journal_entry(entry);
        assert!(entry.message_key.is_none());
        assert!(entry.message_value_a.is_none());
        assert!(entry.message_value_b.is_none());

        let mut bounded = JournalEntry {
            id: "valid".into(), timestamp: "now".into(), task_id: "task".into(),
            task_type: "training".into(), level: "info".into(), status: "running".into(),
            message: "worker event".into(), error_code: None,
            message_key: Some("trainingStep".into()), message_value_a: Some(u64::MAX), message_value_b: Some(12), progress: None,
        };
        bounded = super::sanitize_loaded_journal_entry(bounded);
        assert_eq!(bounded.message_key.as_deref(), Some("trainingStep"));
        assert!(super::supported_worker_message_key("taskStarted"));
        assert!(super::supported_worker_message_key("managedServerStopped"));
        assert!(super::supported_worker_message_key("serverMonitorFailed"));
        assert!(super::supported_worker_message_key("workerOutputReadFailed"));
        assert!(bounded.message_value_a.is_none());
        assert_eq!(bounded.message_value_b, Some(12));
    }

    #[test]
    fn native_journal_events_map_to_localized_message_keys() {
        assert_eq!(super::native_journal_message_key("voice", "running"), Some("voiceTaskStarted"));
        assert_eq!(super::native_journal_message_key("voice", "completed"), Some("voiceTaskCompleted"));
        assert_eq!(super::native_journal_message_key("server", "running"), Some("serverStarted"));
        assert_eq!(super::native_journal_message_key("network", "catalog_available"), Some("serverCatalogAvailable"));
        assert_eq!(super::native_journal_message_key("runtime", "generation_verified"), Some("runtimeGenerationVerified"));
        assert_eq!(super::native_journal_message_key("unknown", "failed"), Some("taskFailed"));
        assert_eq!(super::native_journal_message_key("unknown", "status"), None);
    }

    #[test]
    fn worker_message_metadata_requires_known_version_and_bounded_values() {
        let valid = serde_json::json!({"messageNamespace":"askozero.worker-message","messageVersion":1,"messageKey":"trainingStep","messageValueA":3,"messageValueB":10});
        assert_eq!(super::worker_message_metadata(&valid), (Some("trainingStep".to_string()), Some(3), Some(10)));
        let unknown = serde_json::json!({"messageNamespace":"askozero.worker-message","messageVersion":2,"messageKey":"trainingStep","messageValueA":3});
        assert_eq!(super::worker_message_metadata(&unknown), (None, None, None));
        let injected = serde_json::json!({"messageNamespace":"askozero.worker-message","messageVersion":1,"messageKey":"../../path","messageValueA":3});
        assert_eq!(super::worker_message_metadata(&injected), (None, None, None));
        let oversized = serde_json::json!({"messageNamespace":"askozero.worker-message","messageVersion":1,"messageKey":"trainingStep","messageValueA":u64::MAX,"messageValueB":10});
        assert_eq!(super::worker_message_metadata(&oversized), (Some("trainingStep".to_string()), None, Some(10)));
    }

    #[tokio::test]
    async fn managed_engine_log_stream_redacts_secrets_and_bounds_unterminated_lines() {
        use tokio::io::AsyncWriteExt;
        let path = std::env::temp_dir().join(format!("askozero-log-test-{}.log", Uuid::new_v4()));
        let file = std::fs::OpenOptions::new().create_new(true).write(true).open(&path).unwrap();
        let log = std::sync::Arc::new(tokio::sync::Mutex::new(tokio::fs::File::from_std(file)));
        let (mut writer, reader) = tokio::io::duplex(4096);
        let written = std::sync::Arc::new(AtomicU64::new(0));
        let notice = std::sync::Arc::new(AtomicBool::new(false));
        let drain = tokio::spawn(super::drain_sanitized_server_stream(reader, log.clone(), written, notice, "stderr"));
        writer.write_all(b"clientSecret=server-secret Authorization: Bearer bearer-secret\n").await.unwrap();
        writer.write_all(&vec![b'x'; super::SERVER_LOG_LINE_LIMIT + 10]).await.unwrap();
        drop(writer);
        drain.await.unwrap();
        drop(log);
        let contents = std::fs::read_to_string(&path).unwrap();
        let _ = std::fs::remove_file(&path);
        assert!(!contents.contains("server-secret"));
        assert!(!contents.contains("bearer-secret"));
        assert!(contents.contains("[REDACTED]"));
        assert!(contents.contains("line truncated: exceeded 64 KiB"));
        assert!(contents.len() < 2048);
    }

    #[test]
    fn server_log_budget_is_atomic_and_never_reserves_past_the_limit() {
        let counter = AtomicU64::new(super::SERVER_LOG_FILE_LIMIT_BYTES - 4);
        assert!(super::reserve_server_log_bytes(&counter, 4));
        assert_eq!(counter.load(Ordering::Acquire), super::SERVER_LOG_FILE_LIMIT_BYTES);
        assert!(!super::reserve_server_log_bytes(&counter, 1));
        assert_eq!(counter.load(Ordering::Acquire), super::SERVER_LOG_FILE_LIMIT_BYTES);
    }

    #[test]
    fn server_log_rotation_keeps_only_the_configured_number_of_backups() {
        let root = std::env::temp_dir().join(format!("askozero-rotate-test-{}", Uuid::new_v4()));
        std::fs::create_dir_all(&root).unwrap();
        let active = root.join("llama-test.log");
        std::fs::write(&active, vec![b'a'; super::SERVER_LOG_FILE_LIMIT_BYTES as usize]).unwrap();
        for index in 1..=super::SERVER_LOG_BACKUP_LIMIT {
            std::fs::write(super::server_log_backup_path(&active, index), format!("backup-{index}")).unwrap();
        }
        super::rotate_server_log_if_needed(&active).unwrap();
        assert!(!active.exists());
        assert!(super::server_log_backup_path(&active, 1).exists());
        assert!(super::server_log_backup_path(&active, super::SERVER_LOG_BACKUP_LIMIT).exists());
        assert_eq!(std::fs::read_dir(&root).unwrap().count(), super::SERVER_LOG_BACKUP_LIMIT);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn managed_engine_logs_are_piped_through_bounded_redaction_before_persistence() {
        let source = include_str!("tasks.rs");
        assert!(source.contains("const SERVER_LOG_LINE_LIMIT: usize = 64 * 1024"));
        assert!(source.contains("tokio::spawn(drain_sanitized_server_stream(stdout, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), \"stdout\")"));
        assert!(source.contains("tokio::spawn(drain_sanitized_server_stream(stderr, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), \"stderr\")"));
        assert!(source.contains("command.as_std_mut()"));
        assert!(source.contains("stdout(Stdio::piped()).stderr(Stdio::piped())"));
        assert!(source.contains("sanitize_diagnostic_message(&line)"));
        let launch = source.split("pub async fn ensure_profile_server").nth(1).unwrap()
            .split("pub async fn restart_managed_profile_server").next().unwrap();
        assert!(!launch.contains("stdout(Stdio::from(log_file))"));
    }

    #[test]
    fn worker_payload_redacts_plain_secret_values_by_json_key() {
        let mut payload = json!({
            "api_key": "plain-api-secret",
            "apiKey": "camel-case-secret",
            "Authorization": "Bearer plain-bearer-secret",
            "nested": {
                "refresh_token": "refresh-secret",
                "cookie": "session=private-cookie",
                "safe_status": "model loaded"
            },
            "items": [{"clientSecret": "client-secret-value"}]
        });

        sanitize_worker_payload(&mut payload);
        let serialized = payload.to_string();
        for secret in [
            "plain-api-secret", "camel-case-secret", "plain-bearer-secret",
            "refresh-secret", "private-cookie", "client-secret-value",
        ] {
            assert!(!serialized.contains(secret), "secret leaked: {secret}");
        }
        assert_eq!(payload["api_key"], "[REDACTED]");
        assert_eq!(payload["nested"]["safe_status"], "model loaded");
    }

    #[test]
    fn deeply_nested_worker_payload_is_sanitized_without_native_stack_recursion() {
        const DEPTH: usize = 4096;
        let result = std::thread::Builder::new()
            .name("askozero-deep-payload-sanitizer-test".into())
            .stack_size(128 * 1024)
            .spawn(|| {
                let mut payload = json!({"api_key": "deep-payload-secret"});
                for _ in 0..DEPTH {
                    payload = serde_json::Value::Array(vec![payload]);
                }

                sanitize_worker_payload(&mut payload);

                let mut cursor = &payload;
                for _ in 0..DEPTH {
                    cursor = cursor.as_array().and_then(|items| items.first())
                        .expect("deep array layer should remain intact");
                }
                assert_eq!(cursor["api_key"], "[REDACTED]");

                // serde_json::Value's ordinary destructor follows nested containers;
                // dismantle this deliberately deep test value iteratively as well.
                let mut pending = vec![payload];
                while let Some(mut item) = pending.pop() {
                    match &mut item {
                        serde_json::Value::Array(items) => pending.extend(items.drain(..)),
                        serde_json::Value::Object(fields) => pending.extend(
                            std::mem::take(fields).into_iter().map(|(_, child)| child)
                        ),
                        _ => {}
                    }
                }
            })
            .expect("test thread should start")
            .join();
        assert!(result.is_ok(), "deep payload traversal must not overflow a small thread stack");
    }

    #[test]
    fn expert_cpu_and_batch_settings_require_advertised_flags() {
        let mut profile = crate::config::ModelProfile::default();
        profile.threads = 5;
        profile.threads_batch = 5;
        profile.batch_size = 512;
        profile.ubatch_size = 128;
        let help = "-t, --threads N -tb, --threads-batch N -b, --batch-size N -ub, --ubatch-size N";
        let args = llama_runtime_options(&profile, help).expect("expert options supported");
        assert_eq!(args, vec!["--threads", "5", "--threads-batch", "5", "--batch-size", "512", "--ubatch-size", "128"]);
        assert!(llama_runtime_options(&profile, "basic help").is_err());
        profile.ubatch_size = 1024;
        assert!(llama_runtime_options(&profile, help).is_err());
    }

}
