mod chat;
mod chat_store;
mod config;
mod compute_backends;
mod error;
mod model_hub;
mod prompt_localization;
mod process_tree;
mod protector;
mod qa_core;
mod state;
mod tasks;
mod worker_protocol;
mod windows_shell;
#[cfg(windows)]
mod native_dxgi;

use chat::{ChatRequest, SynthesisRequest, SynthesisResponse};
use config::{AppConfig, AppSnapshot, MigrationReport, MigrationWarning, ModelInfo, ModelProfile};
use serde::Serialize;
use futures_util::FutureExt;
use base64::Engine as _;
use serde_json::{json, Value};
use state::AppState;
use error::{command_error, command_error_with_detail, AppErrorCode};
use std::{future::Future, panic::AssertUnwindSafe, path::{Path, PathBuf}, process::{ExitStatus, Stdio}, sync::OnceLock, time::{Duration, Instant}};
use tauri::{AppHandle, Emitter, Manager, State, WebviewUrl, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_dialog::DialogExt;
use tokio::{io::{AsyncBufReadExt, AsyncRead, AsyncReadExt, AsyncWriteExt, BufReader}, process::{Child, Command}};
use uuid::Uuid;

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct DetectedServer {
    profile: ModelProfile,
    models: Vec<ModelInfo>,
    rating: String,
    message: String,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct VideoServerCheck {
    status: String,
    details: String,
    reachable: bool,
    workflows_ready: usize,
    workflows_total: usize,
}

async fn register_request_cancellation(state: &AppState, request_id: &str) -> Result<tokio::sync::oneshot::Receiver<()>, String> {
    let (sender, receiver) = tokio::sync::oneshot::channel();
    let mut tokens = state.chat_cancel_tokens.lock().await;
    if tokens.contains_key(request_id) {
        return Err(command_error(AppErrorCode::AlreadyRunning));
    }
    tokens.insert(request_id.to_string(), sender);
    Ok(receiver)
}

async fn unregister_request_cancellation(state: &AppState, request_id: &str) {
    state.chat_cancel_tokens.lock().await.remove(request_id);
}

/// Prevent an unexpected Rust unwind inside a long-running user action from
/// tearing down the entire Tauri application. The global panic hook still
/// records the original location in the local panic log for diagnosis.
async fn protect_native_command<T, F>(operation: F) -> Result<T, String>
where
    F: Future<Output = Result<T, String>>,
{
    match AssertUnwindSafe(operation).catch_unwind().await {
        Ok(result) => result,
        Err(payload) => {
            let panic_message = payload.downcast_ref::<&str>().copied()
                .or_else(|| payload.downcast_ref::<String>().map(String::as_str))
                .unwrap_or("Rust operation panicked; see the sanitized panic log for the source location.");
            Err(error::command_error_with_detail(
                AppErrorCode::ProcessFailed,
                &format!("Native operation failed unexpectedly: {panic_message}"),
            ))
        }
    }
}

#[cfg(test)]
mod speech_argument_template_tests {
    use super::render_speech_arguments;

    #[test]
    fn generic_stt_template_substitutes_paths_and_runtime_values_without_a_shell() {
        let rendered = render_speech_arguments(
            r#"["--model","{model}","--input","{input}","--language","{language}","--threads","{threads}","--output","{output}"]"#,
            &[
                ("model", "C:/models/speech.bin".into()),
                ("input", "C:/temp/input.wav".into()),
                ("language", "ru".into()),
                ("threads", "4".into()),
                ("output", "C:/temp/output.txt".into()),
            ],
            "recognition",
        ).expect("valid generic STT template");
        assert_eq!(rendered, vec!["--model".to_string(), "C:/models/speech.bin".to_string(), "--input".to_string(), "C:/temp/input.wav".to_string(), "--language".to_string(), "ru".to_string(), "--threads".to_string(), "4".to_string(), "--output".to_string(), "C:/temp/output.txt".to_string()]);
    }

    #[test]
    fn empty_optional_speaker_removes_the_entire_flag_value_pair() {
        let rendered = render_speech_arguments(
            r#"["--model","{model}","--output","{output}","--speaker","{speaker}","--speed","{speed}"]"#,
            &[
                ("model", "model.bin".into()),
                ("output", "output.wav".into()),
                ("speaker", String::new()),
                ("speed", "1.0".into()),
            ],
            "synthesis",
        ).expect("valid generic TTS template");
        assert_eq!(rendered, vec!["--model".to_string(), "model.bin".to_string(), "--output".to_string(), "output.wav".to_string(), "--speed".to_string(), "1.0".to_string()]);
    }

    #[test]
    fn transcription_uses_stdout_when_output_file_is_missing_or_empty() {
        let (bytes, source) = super::choose_transcription_output(Some(Vec::new()), b"recognized speech".to_vec());
        assert_eq!(bytes, b"recognized speech");
        assert_eq!(source, "stdout");
        let (bytes, source) = super::choose_transcription_output(None, b"stdout transcript".to_vec());
        assert_eq!(bytes, b"stdout transcript");
        assert_eq!(source, "stdout");
    }

    #[test]
    fn transcription_prefers_nonempty_output_file_over_stdout_diagnostics() {
        let (bytes, source) = super::choose_transcription_output(Some(b"file transcript".to_vec()), b"engine progress".to_vec());
        assert_eq!(bytes, b"file transcript");
        assert_eq!(source, "output_file");
    }

    #[test]
    fn transcription_reports_empty_when_both_result_channels_are_empty() {
        let (bytes, source) = super::choose_transcription_output(Some(b"  \n".to_vec()), Vec::new());
        assert!(bytes.is_empty());
        assert_eq!(source, "empty");
    }

    #[test]
    fn generic_tts_template_can_receive_text_as_a_regular_argument() {
        let rendered = render_speech_arguments(
            r#"["--model","{model}","--text","{text}","--output","{output}"]"#,
            &[
                ("model", "voice.model".into()),
                ("text", "Hello from ASKOZERO".into()),
                ("output", "speech.wav".into()),
            ],
            "synthesis",
        ).expect("valid argument-based TTS template");
        assert_eq!(rendered, vec!["--model".to_string(), "voice.model".to_string(), "--text".to_string(), "Hello from ASKOZERO".to_string(), "--output".to_string(), "speech.wav".to_string()]);
    }

    #[test]
    fn malformed_templates_and_unknown_placeholders_are_rejected() {
        let values = [("model", "model.bin".into())];
        assert!(render_speech_arguments("{not-json}", &values, "speech").is_err());
        assert!(render_speech_arguments(r#"["{unknown}"]"#, &values, "speech").is_err());
        assert!(render_speech_arguments("[]", &values, "speech").is_err());
    }
}

#[cfg(test)]
mod command_panic_boundary_tests {
    use super::protect_native_command;

    #[tokio::test]
    async fn panic_inside_a_protected_native_action_becomes_a_command_error() {
        let result = protect_native_command(async {
            panic!("synthetic command panic for regression test");
            #[allow(unreachable_code)]
            Ok::<(), String>(())
        }).await;
        assert!(result.is_err());
    }

    #[tokio::test]
    async fn ordinary_native_errors_are_preserved_by_the_panic_boundary() {
        let result = protect_native_command(async {
            Err::<(), String>("ordinary command failure".to_string())
        }).await;
        assert_eq!(result.unwrap_err(), "ordinary command failure");
    }
}

const DATA_ROOT_REGISTRY_KEY: &str = r"HKCU\Software\ASKOZERO\AIHub";
const DATA_ROOT_REGISTRY_VALUE: &str = "DataRoot";
const DATA_ROOT_CONSENT_VALUE: &str = "StorageRootExplicitV1";
const DATA_ROOT_CONSENT_TOKEN: &str = "USER_SELECTED_V1";
const DATA_ROOT_PENDING_VALUE: &str = "PendingDataRoot";
const DATA_ROOT_NOT_SELECTED: &str = "Расположение данных ASKOZERO ещё не выбрано. Выберите папку хранения в первом запуске; приложение не будет самостоятельно выбирать диск или создавать ASKOZERO_DATA на C:.";

/// Validates a local Windows drive path and returns its volume root.
/// UNC/network paths and non-drive namespaces are rejected.
#[cfg(windows)]
fn windows_volume_root(path: &Path) -> Result<PathBuf, String> {
    if !path.is_absolute() {
        return Err("Путь должен быть абсолютным и находиться на локальном диске с буквой.".into());
    }
    let mut components = path.components();
    let prefix = components.next().ok_or_else(|| "Не удалось определить диск: выберите локальный диск с буквой.".to_string())?;
    let std::path::Component::Prefix(prefix) = prefix else {
        return Err("Путь должен находиться на локальном диске с буквой, например D:\\.".into());
    };
    match prefix.kind() {
        std::path::Prefix::Disk(drive) | std::path::Prefix::VerbatimDisk(drive) => {
            Ok(PathBuf::from(format!("{}:\\", drive as char)))
        }
        _ => Err("Поддерживаются локальные диски Windows с буквами (например D:), но не UNC-сетевые пути.".into()),
    }
}

/// Used ONLY to locate data created by older releases that implicitly stored
/// ASKOZERO_DATA beside the executable's volume. It is never an active/default
/// storage resolver and this function must never create anything on that volume.
fn legacy_executable_volume_root() -> Result<PathBuf, String> {
    let executable = std::env::current_exe()
        .map_err(|error| format!("Не удалось определить расположение ASKOZERO.exe для поиска старых данных: {error}"))?;
    #[cfg(windows)]
    { windows_volume_root(&executable) }
    #[cfg(not(windows))]
    {
        executable.ancestors().last().map(Path::to_path_buf)
            .ok_or_else(|| "Не удалось определить корень тома старого расположения данных".to_string())
    }
}

#[cfg(windows)]
fn data_root_override_cache() -> &'static std::sync::RwLock<Option<Option<PathBuf>>> {
    static CACHE: OnceLock<std::sync::RwLock<Option<Option<PathBuf>>>> = OnceLock::new();
    CACHE.get_or_init(|| std::sync::RwLock::new(None))
}

#[cfg(windows)]
fn read_data_root_override() -> Option<PathBuf> {
    if let Ok(cache) = data_root_override_cache().read() {
        if let Some(value) = cache.as_ref() { return value.clone(); }
    }
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    let output = std::process::Command::new("reg.exe")
        .creation_flags(CREATE_NO_WINDOW)
        .args(["query", DATA_ROOT_REGISTRY_KEY, "/v", DATA_ROOT_REGISTRY_VALUE])
        .output().ok();
    let discovered = output.and_then(|output| {
        if !output.status.success() { return None; }
        let stdout = String::from_utf8_lossy(&output.stdout);
        stdout.lines().find_map(|line| {
            let (_, value) = line.split_once("REG_SZ")?;
            let value = value.trim();
            (!value.is_empty()).then(|| PathBuf::from(value))
        })
    });
    if let Ok(mut cache) = data_root_override_cache().write() { *cache = Some(discovered.clone()); }
    discovered
}

#[cfg(not(windows))]
fn read_data_root_override() -> Option<PathBuf> { None }

/// The consent marker distinguishes a user-confirmed location from legacy
/// DataRoot values written by older builds or left by an interrupted setup.
#[cfg(windows)]
fn has_explicit_storage_consent() -> bool {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    let output = std::process::Command::new("reg.exe")
        .creation_flags(CREATE_NO_WINDOW)
        .args(["query", DATA_ROOT_REGISTRY_KEY, "/v", DATA_ROOT_CONSENT_VALUE])
        .output().ok();
    output.and_then(|output| {
        if !output.status.success() { return None; }
        String::from_utf8_lossy(&output.stdout).lines().find_map(|line| {
            let (_, value) = line.split_once("REG_SZ")?;
            Some(value.trim() == DATA_ROOT_CONSENT_TOKEN)
        })
    }).unwrap_or(false)
}

#[cfg(not(windows))]
fn has_explicit_storage_consent() -> bool { false }

#[cfg(windows)]
fn read_registry_path_value(value_name: &str) -> Option<PathBuf> {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    let output = std::process::Command::new("reg.exe")
        .creation_flags(CREATE_NO_WINDOW)
        .args(["query", DATA_ROOT_REGISTRY_KEY, "/v", value_name])
        .output().ok()?;
    if !output.status.success() { return None; }
    String::from_utf8_lossy(&output.stdout).lines().find_map(|line| {
        let (_, value) = line.split_once("REG_SZ")?;
        let value = value.trim();
        (!value.is_empty()).then(|| PathBuf::from(value))
    })
}

#[cfg(windows)]
fn write_registry_path_value(value_name: &str, path: &Path) -> Result<(), String> {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    let output = std::process::Command::new("reg.exe")
        .creation_flags(CREATE_NO_WINDOW)
        .args(["add", DATA_ROOT_REGISTRY_KEY, "/v", value_name, "/t", "REG_SZ", "/d"])
        .arg(path.as_os_str())
        .args(["/f"])
        .output().map_err(|error| format!("Не удалось сохранить путь {value_name} в настройках Windows: {error}"))?;
    if !output.status.success() {
        return Err(format!("Windows не сохранила путь {value_name}: {}", String::from_utf8_lossy(&output.stderr).trim()));
    }
    Ok(())
}

#[cfg(windows)]
fn delete_registry_value(value_name: &str) -> Result<(), String> {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    let output = std::process::Command::new("reg.exe")
        .creation_flags(CREATE_NO_WINDOW)
        .args(["delete", DATA_ROOT_REGISTRY_KEY, "/v", value_name, "/f"])
        .output().map_err(|error| format!("Не удалось удалить временный параметр {value_name}: {error}"))?;
    if output.status.success() { return Ok(()); }
    let stderr = String::from_utf8_lossy(&output.stderr);
    if stderr.to_lowercase().contains("unable to find") || stderr.to_lowercase().contains("не удается найти") { return Ok(()); }
    Err(format!("Не удалось очистить временный параметр {value_name}: {}", stderr.trim()))
}

#[cfg(windows)]
fn read_pending_data_root() -> Option<PathBuf> { read_registry_path_value(DATA_ROOT_PENDING_VALUE) }

#[cfg(not(windows))]
fn read_pending_data_root() -> Option<PathBuf> { None }

#[cfg(windows)]
fn write_pending_data_root(path: &Path) -> Result<(), String> {
    write_registry_path_value(DATA_ROOT_PENDING_VALUE, path)
}

#[cfg(not(windows))]
fn write_pending_data_root(_path: &Path) -> Result<(), String> {
    Err("Изменение расположения данных поддерживается в Windows-версии ASKOZERO.".into())
}

#[cfg(windows)]
fn clear_pending_data_root() -> Result<(), String> { delete_registry_value(DATA_ROOT_PENDING_VALUE) }

#[cfg(not(windows))]
fn clear_pending_data_root() -> Result<(), String> { Ok(()) }

/// Returns a user-confirmed path only. An old registry path without the
/// consent marker is migration input, never an active/default location.
#[cfg(windows)]
fn selected_data_root_override() -> Result<Option<PathBuf>, String> {
    if !has_explicit_storage_consent() { return Ok(None); }
    match read_data_root_override() {
        Some(path) => {
            let _ = windows_volume_root(&path)?;
            Ok(Some(path))
        }
        None => Ok(None),
    }
}

#[cfg(not(windows))]
fn selected_data_root_override() -> Result<Option<PathBuf>, String> { Ok(None) }

pub(crate) fn app_data_dir(_app: &AppHandle) -> Result<PathBuf, String> {
    match selected_data_root_override()? {
        Some(path) if path.is_dir() => Ok(path),
        Some(path) => Err(format!("Выбранное расположение ASKOZERO недоступно: {}. Подключите диск или выберите другое место. Автоматический переход на другой диск запрещён.", path.display())),
        None => Err(DATA_ROOT_NOT_SELECTED.into()),
    }
}

fn legacy_roaming_app_data_dir() -> Option<PathBuf> {
    std::env::var_os("APPDATA").map(PathBuf::from).map(|path| path.join("com.askozero.aihub"))
}

fn legacy_local_app_data_dir() -> Option<PathBuf> {
    std::env::var_os("LOCALAPPDATA").map(PathBuf::from).map(|path| path.join("com.askozero.aihub"))
}

/// Checks that a previously user-selected directory still exists and is
/// writable. This probe is only ever created inside the previously selected
/// directory; a failed check never triggers a fallback path.
fn validate_existing_selected_root(path: &Path) -> Result<(), String> {
    if !path.is_dir() {
        return Err(format!("Выбранная папка данных не найдена: {}. Выберите новое расположение; ASKOZERO не будет создавать копию на другом диске.", path.display()));
    }
    let probe = path.join(format!(".askozero-startup-write-test-{}", Uuid::new_v4().simple()));
    std::fs::write(&probe, b"ASKOZERO explicit storage root probe")
        .map_err(|error| format!("Нет доступа к выбранной папке данных {}: {error}", path.display()))?;
    std::fs::remove_file(&probe)
        .map_err(|error| format!("Не удалось удалить временную проверку из {}: {error}", path.display()))?;
    Ok(())
}

/// Tauri's WebView2, cache and log paths use this override. TEMP/TMP are also
/// redirected before any worker/runtime threads start, so child tools inherit
/// the same user-selected storage location.
fn prepare_selected_runtime_directories(root: &Path) -> Result<(), String> {
    validate_existing_selected_root(root)?;

    // Every persistent ASKOZERO/Tauri directory is nested below the exact
    // root explicitly selected by the user. Do not leave WebView2, config,
    // cache, log or temp data in the Windows profile or executable drive.
    for name in ["config", "webview2", "cache", "logs", "temp"] {
        let directory = root.join(name);
        std::fs::create_dir_all(&directory).map_err(|error| format!(
            "Не удалось подготовить каталог {} внутри выбранного хранилища {}: {error}",
            directory.display(), root.display()
        ))?;
    }

    // Child tools inherit these locations. Set them before Tokio, Worker,
    // WebView and model/media subprocesses start. This keeps common AI-model
    // and package caches under the same user-approved storage root rather
    // than silently using profile defaults such as C:\Users\...\.cache.
    let cache = root.join("cache");
    let legacy_model_repositories = cache.join("huggingface");
    // Reuse a pre-existing cache without moving or deleting it. Fresh profiles
    // always use the provider-neutral directory name below.
    let model_repositories = if legacy_model_repositories.is_dir() {
        legacy_model_repositories
    } else {
        cache.join("model-repositories")
    };
    let environment_directories = [
        ("TEMP", root.join("temp")),
        ("TMP", root.join("temp")),
        ("TMPDIR", root.join("temp")),
        ("XDG_CACHE_HOME", cache.clone()),
        // Third-party runtime variables keep their upstream names for compatibility,
        // but all on-disk directories remain provider-neutral and user-owned.
        ("HF_HOME", model_repositories.clone()),
        ("HF_HUB_CACHE", model_repositories.join("hub")),
        ("HUGGINGFACE_HUB_CACHE", model_repositories.join("hub")),
        ("HF_DATASETS_CACHE", model_repositories.join("datasets")),
        ("HF_MODULES_CACHE", model_repositories.join("modules")),
        ("HF_ASSETS_CACHE", model_repositories.join("assets")),
        ("TRANSFORMERS_CACHE", cache.join("transformers")),
        ("DIFFUSERS_CACHE", cache.join("diffusers")),
        ("TORCH_HOME", cache.join("torch")),
        ("TORCHINDUCTOR_CACHE_DIR", cache.join("torchinductor")),
        ("TORCH_EXTENSIONS_DIR", cache.join("torch-extensions")),
        ("TRITON_CACHE_DIR", cache.join("triton")),
        ("NUMBA_CACHE_DIR", cache.join("numba")),
        ("CUPY_CACHE_DIR", cache.join("cupy")),
        ("CUDA_CACHE_PATH", cache.join("cuda")),
        ("SENTENCE_TRANSFORMERS_HOME", cache.join("sentence-transformers")),
        ("PYTHONPYCACHEPREFIX", cache.join("python-bytecode")),
        ("MPLCONFIGDIR", root.join("config").join("matplotlib")),
        ("YOLO_CONFIG_DIR", root.join("config").join("ultralytics")),
        ("PIP_CACHE_DIR", cache.join("pip")),
        ("UV_CACHE_DIR", cache.join("uv")),
    ];
    for (name, directory) in &environment_directories {
        std::fs::create_dir_all(directory).map_err(|error| format!(
            "Не удалось подготовить каталог {name} внутри выбранного хранилища {}: {error}",
            directory.display()
        ))?;
    }
    for (name, directory) in environment_directories {
        std::env::set_var(name, directory.to_string_lossy().as_ref());
    }
    Ok(())
}

fn files_are_identical(left: &Path, right: &Path) -> Result<bool, String> {
    use std::io::Read;
    let left_file = std::fs::File::open(left).map_err(|e| format!("Не удалось прочитать {}: {e}", left.display()))?;
    let right_file = std::fs::File::open(right).map_err(|e| format!("Не удалось прочитать {}: {e}", right.display()))?;
    let left_len = left_file.metadata().map_err(|e| format!("Не удалось проверить {}: {e}", left.display()))?.len();
    let right_len = right_file.metadata().map_err(|e| format!("Не удалось проверить {}: {e}", right.display()))?.len();
    if left_len != right_len { return Ok(false); }
    let mut left_reader = std::io::BufReader::new(left_file);
    let mut right_reader = std::io::BufReader::new(right_file);
    let mut left_buffer = [0u8; 64 * 1024];
    let mut right_buffer = [0u8; 64 * 1024];
    loop {
        let left_count = left_reader.read(&mut left_buffer).map_err(|e| format!("Ошибка чтения {}: {e}", left.display()))?;
        let right_count = right_reader.read(&mut right_buffer).map_err(|e| format!("Ошибка чтения {}: {e}", right.display()))?;
        if left_count != right_count || left_buffer[..left_count] != right_buffer[..right_count] { return Ok(false); }
        if left_count == 0 { return Ok(true); }
    }
}

/// Copies a file to a new path without replacing an existing file.
fn copy_file_new(source: &Path, destination: &Path) -> Result<(), String> {
    if let Some(parent) = destination.parent() {
        std::fs::create_dir_all(parent).map_err(|e| format!("Не удалось создать {}: {e}", parent.display()))?;
    }
    let mut input = std::fs::File::open(source).map_err(|e| format!("Не удалось открыть источник {}: {e}", source.display()))?;
    let mut output = std::fs::OpenOptions::new().write(true).create_new(true).open(destination)
        .map_err(|e| format!("Не удалось создать целевой файл {}: {e}", destination.display()))?;
    if let Err(error) = std::io::copy(&mut input, &mut output) {
        drop(output);
        let _ = std::fs::remove_file(destination);
        return Err(format!("Не удалось скопировать {}: {error}", source.display()));
    }
    if let Err(error) = output.sync_all() {
        drop(output);
        let _ = std::fs::remove_file(destination);
        return Err(format!("Не удалось зафиксировать копию {}: {error}", destination.display()));
    }
    Ok(())
}

fn unique_conflict_path(
    source: &Path,
    destination_root: &Path,
    source_label: &str,
    relative: &Path,
    is_dir: bool,
) -> Result<PathBuf, String> {
    let parent = relative.parent().unwrap_or_else(|| Path::new(""));
    let file_name = relative.file_name().ok_or_else(|| "Не удалось определить имя конфликтующего файла.".to_string())?;
    let conflict_parent = destination_root.join("migration_conflicts").join(source_label).join(parent);
    std::fs::create_dir_all(&conflict_parent).map_err(|e| format!("Не удалось создать архив конфликтов {}: {e}", conflict_parent.display()))?;
    let original = conflict_parent.join(file_name);
    for index in 0..10_000u32 {
        let candidate = if index == 0 {
            original.clone()
        } else {
            let name = file_name.to_string_lossy();
            let suffix = format!(".conflict-{index}");
            if is_dir {
                conflict_parent.join(format!("{name}{suffix}"))
            } else {
                let path = Path::new(name.as_ref());
                let stem = path.file_stem().unwrap_or(file_name).to_string_lossy();
                match path.extension() {
                    Some(extension) => conflict_parent.join(format!("{stem}{suffix}.{}", extension.to_string_lossy())),
                    None => conflict_parent.join(format!("{name}{suffix}")),
                }
            }
        };
        if !candidate.exists() { return Ok(candidate); }
        if !is_dir && candidate.is_file() && files_are_identical(source, &candidate)? {
            return Ok(candidate);
        }
    }
    Err(format!("Не удалось подобрать свободное имя для архива конфликта {}", original.display()))
}

fn copy_tree_new(source: &Path, destination: &Path, depth: usize) -> Result<(), String> {
    if depth > 64 { return Err("Слишком глубокая структура папки данных; архивирование остановлено.".into()); }
    let metadata = std::fs::symlink_metadata(source).map_err(|e| format!("Не удалось проверить источник {}: {e}", source.display()))?;
    if metadata.file_type().is_symlink() { return Ok(()); }
    if metadata.is_file() { return copy_file_new(source, destination); }
    if !metadata.is_dir() { return Ok(()); }
    std::fs::create_dir(destination).map_err(|e| format!("Не удалось создать архивный каталог {}: {e}", destination.display()))?;
    for entry in std::fs::read_dir(source).map_err(|e| format!("Не удалось прочитать {}: {e}", source.display()))? {
        let entry = entry.map_err(|e| format!("Не удалось прочитать элемент папки данных: {e}"))?;
        copy_tree_new(&entry.path(), &destination.join(entry.file_name()), depth + 1)?;
    }
    Ok(())
}

/// Migrates one legacy tree into the user-selected data root. Identical files
/// are skipped. Different files are preserved under migration_conflicts/<source>
/// rather than overwriting either copy or aborting the entire migration.
fn copy_tree_preserving_conflicts(
    source_root: &Path,
    source: &Path,
    destination_root: &Path,
    conflict_root: &Path,
    source_label: &str,
    depth: usize,
) -> Result<(), String> {
    if depth > 64 { return Err("Слишком глубокая структура старого хранилища; перенос остановлен.".into()); }
    let metadata = match std::fs::symlink_metadata(source) {
        Ok(value) => value,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(error) => return Err(format!("Не удалось проверить источник {}: {error}", source.display())),
    };
    if metadata.file_type().is_symlink() { return Ok(()); }
    let relative = source.strip_prefix(source_root).map_err(|_| "Источник миграции вышел за пределы исходного хранилища.".to_string())?;
    let destination = destination_root.join(relative);

    if metadata.is_file() {
        match std::fs::symlink_metadata(&destination) {
            Ok(existing) if existing.is_file() && !existing.file_type().is_symlink() => {
                if files_are_identical(source, &destination)? { return Ok(()); }
            }
            Ok(_) => {},
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return copy_file_new(source, &destination),
            Err(error) => return Err(format!("Не удалось проверить назначение {}: {error}", destination.display())),
        }
        let destination_prefix = destination_root.strip_prefix(conflict_root).unwrap_or_else(|_| Path::new(""));
        let conflict_relative = destination_prefix.join(relative);
        let conflict = unique_conflict_path(source, conflict_root, source_label, &conflict_relative, false)?;
        if conflict.is_file() && files_are_identical(source, &conflict)? { return Ok(()); }
        copy_file_new(source, &conflict).map_err(|e| format!("Конфликт {} сохранён не полностью: {e}", conflict_relative.display()))?;
        eprintln!("[Storage Migration][CONFLICT_PRESERVED] source={} archive={}", source.display(), conflict.display());
        return Ok(());
    }

    if !metadata.is_dir() { return Ok(()); }
    match std::fs::symlink_metadata(&destination) {
        Ok(existing) if existing.is_dir() && !existing.file_type().is_symlink() => {},
        Ok(_) => {
            let destination_prefix = destination_root.strip_prefix(conflict_root).unwrap_or_else(|_| Path::new(""));
            let conflict_relative = destination_prefix.join(relative);
            let conflict = unique_conflict_path(source, conflict_root, source_label, &conflict_relative, true)?;
            copy_tree_new(source, &conflict, depth + 1)?;
            eprintln!("[Storage Migration][DIRECTORY_CONFLICT_PRESERVED] source={} archive={}", source.display(), conflict.display());
            return Ok(());
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            std::fs::create_dir_all(&destination).map_err(|e| format!("Не удалось создать {}: {e}", destination.display()))?;
        }
        Err(error) => return Err(format!("Не удалось проверить каталог {}: {error}", destination.display())),
    }
    for entry in std::fs::read_dir(source).map_err(|e| format!("Не удалось прочитать {}: {e}", source.display()))? {
        let entry = entry.map_err(|e| format!("Не удалось прочитать элемент старого хранилища: {e}"))?;
        copy_tree_preserving_conflicts(source_root, &entry.path(), destination_root, conflict_root, source_label, depth + 1)?;
    }
    Ok(())
}

fn migrate_legacy_sources_into_once(target: &Path, previous_root: Option<&Path>) -> Result<(), String> {
    let marker = target.join(".explicit_storage_migration_v1_complete");
    if marker.is_file() { return Ok(()); }

    let mut sources: Vec<(String, PathBuf, PathBuf)> = Vec::new();
    if let Some(previous) = previous_root {
        if previous.is_dir() && !same_storage_path(previous, target) {
            if storage_paths_overlap(previous, target) {
                return Err(format!(
                    "Выбранная папка {} пересекается с прежним хранилищем {}. Выберите отдельную папку, чтобы ASKOZERO не копировал каталог внутрь самого себя.",
                    target.display(), previous.display()
                ));
            }
            sources.push(("previous-selected-root".into(), previous.to_path_buf(), target.to_path_buf()));
        }
    }

    // Read-only compatibility import for old releases that used an inferred
    // drive. These paths are consulted ONLY after the user chose a destination;
    // they are never active roots and are never created by this release.
    let mut legacy_drive_roots = Vec::new();
    if let Ok(volume) = legacy_executable_volume_root() {
        legacy_drive_roots.push(("legacy-executable-drive", volume.join("ASKOZERO_DATA")));
    }
    #[cfg(windows)]
    if let Some(system_drive) = std::env::var_os("SystemDrive") {
        let drive = system_drive.to_string_lossy().trim().trim_end_matches(|ch: char| ch == '\\' || ch == '/').to_string();
        if drive.len() == 2 && drive.ends_with(':') {
            legacy_drive_roots.push(("legacy-system-drive", PathBuf::from(format!("{}\\ASKOZERO_DATA", drive))));
        }
    }
    for (label, legacy_root) in legacy_drive_roots {
        if legacy_root.is_dir() && !same_storage_path(&legacy_root, target)
            && !sources.iter().any(|(_, path, _)| same_storage_path(path, &legacy_root))
        {
            if storage_paths_overlap(&legacy_root, target) {
                return Err(format!(
                    "Выбранная папка {} пересекается со старым хранилищем {}. Выберите независимую папку; старые данные не изменены.",
                    target.display(), legacy_root.display()
                ));
            }
            sources.push((label.into(), legacy_root, target.to_path_buf()));
        }
    }

    if let Some(legacy_appdata) = legacy_roaming_app_data_dir() {
        if legacy_appdata.is_dir() && !same_storage_path(&legacy_appdata, target)
            && !sources.iter().any(|(_, path, _)| same_storage_path(path, &legacy_appdata))
        {
            if storage_paths_overlap(&legacy_appdata, target) {
                return Err(format!("Выбранное хранилище {} пересекается с прежними данными AppData {}. Выберите отдельную папку.", target.display(), legacy_appdata.display()));
            }
            sources.push(("legacy-tauri-roaming-data".into(), legacy_appdata.clone(), target.to_path_buf()));
        }
    }

    // Preserve the old WebView2 local-data tree (including localStorage,
    // IndexedDB and cookies) before Tauri's localData directory is redirected.
    if let Some(legacy_local_data) = legacy_local_app_data_dir() {
        let webview_target = target.join("webview2");
        if legacy_local_data.is_dir() && !same_storage_path(&legacy_local_data, &webview_target)
            && !sources.iter().any(|(_, path, _)| same_storage_path(path, &legacy_local_data))
        {
            if storage_paths_overlap(&legacy_local_data, &webview_target) {
                return Err(format!("Выбранный профиль WebView2 {} пересекается со старым профилем {}. Выберите отдельное хранилище.", webview_target.display(), legacy_local_data.display()));
            }
            sources.push(("legacy-tauri-webview-local-data".into(), legacy_local_data.clone(), webview_target));
        }
    }

    if let Some(local_data) = std::env::var_os("LOCALAPPDATA").map(PathBuf::from) {
        let legacy_crash_logs = local_data.join("ASKOZERO AI Hub");
        let crash_log_target = target.join("logs").join("legacy-crash-logs");
        if legacy_crash_logs.is_dir() && !same_storage_path(&legacy_crash_logs, &crash_log_target) {
            sources.push(("legacy-local-crash-logs".into(), legacy_crash_logs, crash_log_target));
        }
    }

    for (label, source_root, destination_root) in sources {
        if storage_paths_overlap(&source_root, &destination_root) {
            return Err(format!("Нельзя переносить хранилище внутрь самого себя: {} → {}. Выберите отдельную папку.", source_root.display(), destination_root.display()));
        }
        copy_tree_preserving_conflicts(&source_root, &source_root, &destination_root, target, &label, 0)?;
        eprintln!("[Storage Migration][SOURCE_IMPORTED] source={} destination={} label={label}", source_root.display(), destination_root.display());
    }

    let marker_tmp = target.join(format!(".explicit_storage_migration_v1_{}.tmp", Uuid::new_v4().simple()));
    std::fs::write(&marker_tmp, b"user-selected-storage-root; conflicts-preserved; source-files-retained\n")
        .map_err(|e| format!("Не удалось записать маркер завершения переноса: {e}"))?;
    std::fs::rename(&marker_tmp, &marker).map_err(|e| {
        let _ = std::fs::remove_file(&marker_tmp);
        format!("Не удалось зафиксировать завершение переноса: {e}")
    })?;
    Ok(())
}

/// Migration is idempotent: identical files are skipped and conflicts are
/// archived. Retry transient Windows sharing violations while the previous
/// WebView2 process finishes releasing its profile after a storage switch.
fn migrate_legacy_sources_into(target: &Path, previous_root: Option<&Path>) -> Result<(), String> {
    let mut last_error = None;
    for attempt in 0..8 {
        match migrate_legacy_sources_into_once(target, previous_root) {
            Ok(()) => return Ok(()),
            Err(error) => {
                last_error = Some(error.clone());
                if attempt < 7 {
                    eprintln!("[Storage Migration][RETRY] attempt={} reason={}", attempt + 1, error);
                    std::thread::sleep(Duration::from_millis(450));
                }
            }
        }
    }
    Err(last_error.unwrap_or_else(|| "Не удалось завершить перенос старых данных.".into()))
}

fn migrate_legacy_app_data(app: &AppHandle) -> Result<(), String> {
    let current = app_data_dir(app)?;
    migrate_legacy_sources_into(&current, None)
}

fn write_data_root_override(path: &Path) -> Result<(), String> {
    #[cfg(windows)]
    {
        // Persist the selected path first and the explicit-consent marker last.
        // A crash before the marker leaves the path inert: startup still asks.
        write_registry_path_value(DATA_ROOT_REGISTRY_VALUE, path)?;
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        let output = std::process::Command::new("reg.exe")
            .creation_flags(CREATE_NO_WINDOW)
            .args(["add", DATA_ROOT_REGISTRY_KEY, "/v", DATA_ROOT_CONSENT_VALUE, "/t", "REG_SZ", "/d", DATA_ROOT_CONSENT_TOKEN, "/f"])
            .output().map_err(|error| format!("Путь записан, но Windows не смогла зафиксировать подтверждение выбора: {error}"))?;
        if !output.status.success() {
            return Err(format!("Путь подготовлен, но выбор не подтверждён в настройках Windows: {}. Исходные данные сохранены; повторно выберите папку.", String::from_utf8_lossy(&output.stderr).trim()));
        }
        if let Ok(mut cache) = data_root_override_cache().write() { *cache = Some(Some(path.to_path_buf())); }
        Ok(())
    }
    #[cfg(not(windows))]
    { let _ = path; Err("Изменение диска хранения поддерживается в Windows-версии ASKOZERO.".into()) }
}

fn storage_path_key(path: &Path) -> String {
    let mut value = path.to_string_lossy().replace('/', "\\").to_lowercase();
    while value.len() > 3 && value.ends_with('\\') { value.pop(); }
    value
}

fn same_storage_path(left: &Path, right: &Path) -> bool {
    #[cfg(windows)]
    { storage_path_key(left) == storage_path_key(right) }
    #[cfg(not(windows))]
    { left == right }
}

fn storage_paths_overlap(left: &Path, right: &Path) -> bool {
    #[cfg(windows)]
    {
        let left = storage_path_key(left);
        let right = storage_path_key(right);
        left == right || left.starts_with(&(right.clone() + "\\")) || right.starts_with(&(left + "\\"))
    }
    #[cfg(not(windows))]
    { left == right || left.starts_with(right) || right.starts_with(left) }
}

fn ensure_data_root_is_separate_from_installation(data_root: &Path, install_dir: &Path) -> Result<(), String> {
    if storage_paths_overlap(data_root, install_dir) {
        return Err(format!(
            "Папка данных {} пересекается с папкой установленного приложения {}. Выберите отдельное расположение. ASKOZERO не будет хранить пользовательские файлы внутри каталога программы.",
            data_root.display(), install_dir.display()
        ));
    }
    Ok(())
}

fn data_root_for_selected_path(selected_path: &Path) -> Result<PathBuf, String> {
    #[cfg(windows)]
    {
        let selected = selected_path.canonicalize().map_err(|e| format!("Не удалось открыть выбранную папку {}: {e}", selected_path.display()))?;
        let volume_root = windows_volume_root(&selected)?;
        if !selected.is_dir() { return Err("Выберите существующую папку для размещения данных ASKOZERO.".into()); }
        let target = if same_storage_path(&selected, &volume_root) {
            volume_root.join("ASKOZERO_DATA")
        } else if selected.file_name().is_some_and(|name| name.to_string_lossy().eq_ignore_ascii_case("ASKOZERO_DATA")) {
            selected
        } else {
            // The user chooses the parent directory. ASKOZERO_DATA is created only
            // inside that explicitly selected location, never at an inferred drive root.
            selected.join("ASKOZERO_DATA")
        };
        let executable = std::env::current_exe()
            .map_err(|error| format!("Не удалось определить папку установленного ASKOZERO: {error}"))?;
        let install_dir = executable.parent()
            .ok_or_else(|| "Не удалось определить папку установленного ASKOZERO.".to_string())?;
        ensure_data_root_is_separate_from_installation(&target, install_dir)?;
        Ok(target)
    }
    #[cfg(not(windows))]
    { let _ = selected_path; Err("Выбор расположения данных поддерживается в Windows-версии ASKOZERO.".into()) }
}

/// Read an external worker's output file without trusting its reported size.
/// Metadata gives an early rejection; `take(max + 1)` also handles a file that
/// grows after the metadata check, so the retained allocation stays bounded.
async fn read_file_capped(path: &Path, max_bytes: usize, label: &str) -> Result<Vec<u8>, String> {
    let file = tokio::fs::File::open(path).await
        .map_err(|error| format!("Не удалось открыть файл {label}: {error}"))?;
    let metadata = file.metadata().await
        .map_err(|error| format!("Не удалось проверить размер файла {label}: {error}"))?;
    if metadata.len() > max_bytes as u64 {
        return Err(format!("Файл {label} превышает допустимый размер ({} МиБ).", max_bytes / (1024 * 1024)));
    }
    let mut reader = file.take((max_bytes as u64).saturating_add(1));
    let mut bytes = Vec::with_capacity(metadata.len().min(max_bytes as u64) as usize);
    reader.read_to_end(&mut bytes).await
        .map_err(|error| format!("Не удалось прочитать файл {label}: {error}"))?;
    if bytes.len() > max_bytes {
        return Err(format!("Файл {label} вырос и превысил допустимый размер ({} МиБ).", max_bytes / (1024 * 1024)));
    }
    Ok(bytes)
}

fn config_path(app: &AppHandle) -> Result<PathBuf, String> {
    Ok(app_data_dir(app)?.join("config").join("app_config.json"))
}

struct BoundedJsonBuffer {
    bytes: Vec<u8>,
    max_bytes: usize,
    exceeded: bool,
}

impl BoundedJsonBuffer {
    fn new(max_bytes: usize) -> Self {
        Self { bytes: Vec::with_capacity(max_bytes.min(64 * 1024)), max_bytes, exceeded: false }
    }
}

impl std::io::Write for BoundedJsonBuffer {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > self.max_bytes.saturating_sub(self.bytes.len()) {
            self.exceeded = true;
            return Err(std::io::Error::new(std::io::ErrorKind::InvalidData, "serialized JSON exceeds configured limit"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
}

fn write_json_atomic(path: &Path, value: &impl Serialize, max_bytes: usize, previous_is_valid: bool) -> Result<(), String> {
    // Serialize into a capped buffer before creating or replacing any on-disk file.
    // This keeps writes consistent with the read limits and preserves the previous
    // config/history unchanged when an oversized payload is rejected.
    let mut buffer = BoundedJsonBuffer::new(max_bytes);
    let serialization = serde_json::to_writer_pretty(&mut buffer, value);
    if buffer.exceeded {
        return Err(command_error(AppErrorCode::ResourceExhausted));
    }
    serialization.map_err(|e| format!("Не удалось сериализовать JSON: {e}"))?;
    let bytes = buffer.bytes;

    let parent = path.parent().ok_or_else(|| "Неверный путь конфигурации".to_string())?;
    std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    let file_name = path.file_name().and_then(|n| n.to_str()).unwrap_or("app_config.json");
    let unique = Uuid::new_v4().simple().to_string();
    let temp = parent.join(format!("{}.{}.tmp", file_name, unique));
    let backup = path.with_extension("json.bak");
    let backup_stage = parent.join(format!("{}.{}.bak-stage", file_name, unique));
    let corrupt_archive = parent.join(format!("{}.{}.corrupt", file_name, unique));
    use std::io::Write;
    let mut file = std::fs::OpenOptions::new().write(true).create_new(true).open(&temp)
        .map_err(|e| format!("Не удалось создать временную конфигурацию: {e}"))?;
    // Keep the guard alive through the rename below; declaring it inside a
    // temporary block would delete the completed temp file before commit.
    let _temp_cleanup = TemporaryFileCleanup::new(temp.clone());
    file.write_all(&bytes).map_err(|e| format!("Не удалось записать конфигурацию: {e}"))?;
    file.sync_all().map_err(|e| format!("Не удалось сохранить конфигурацию на диск: {e}"))?;
    drop(file); // Windows requires the handle to be closed before rename.

    let had_previous = path.is_file();
    let had_backup = backup.exists();
    let mut previous_moved_to_backup = false;
    let mut previous_moved_to_corrupt = false;
    let mut old_backup_staged = false;

    if had_previous && previous_is_valid {
        // Stage, rather than delete, the old backup until the new primary file
        // is committed. This preserves both copies if any rename fails.
        if had_backup {
            std::fs::rename(&backup, &backup_stage)
                .map_err(|e| format!("Не удалось подготовить резервную копию: {e}"))?;
            old_backup_staged = true;
        }
        if let Err(error) = std::fs::rename(path, &backup) {
            if old_backup_staged { let _ = std::fs::rename(&backup_stage, &backup); }
            return Err(format!("Не удалось сохранить предыдущую конфигурацию перед заменой: {error}"));
        }
        previous_moved_to_backup = true;
    } else if had_previous {
        // Never rotate an untrusted/corrupt primary over a known-good .bak.
        // Preserve the damaged original under a unique diagnostic name.
        if let Err(error) = std::fs::rename(path, &corrupt_archive) {
            if old_backup_staged { let _ = std::fs::rename(&backup_stage, &backup); }
            return Err(format!("Не удалось сохранить повреждённый исходный файл перед восстановлением: {error}"));
        }
        previous_moved_to_corrupt = true;
    }

    if let Err(error) = std::fs::rename(&temp, path) {
        if previous_moved_to_backup { let _ = std::fs::rename(&backup, path); }
        if previous_moved_to_corrupt { let _ = std::fs::rename(&corrupt_archive, path); }
        if old_backup_staged { let _ = std::fs::rename(&backup_stage, &backup); }
        return Err(format!("Не удалось заменить конфигурацию: {error}"));
    }

    // The new primary has committed. The previous good primary is now the
    // recovery copy; the older backup can be discarded only at this point.
    if old_backup_staged { let _ = std::fs::remove_file(&backup_stage); }
    Ok(())
}

fn read_app_config_file(path: &Path, max_bytes: usize) -> Result<AppConfig, String> {
    let bytes = qa_core::read_file_bounded(path, max_bytes)
        .map_err(|error| format!("Не удалось безопасно прочитать конфигурацию: {error}"))?;
    serde_json::from_slice::<AppConfig>(&bytes)
        .map_err(|error| format!("Конфигурация повреждена: {error}"))
}

fn load_config_from_files(path: &Path, backup: &Path, max_bytes: usize) -> Result<AppConfig, String> {
    if path.is_file() {
        match read_app_config_file(path, max_bytes) {
            Ok(config) => return Ok(config.migrate()),
            Err(primary_error) if backup.is_file() => {
                let config = read_app_config_file(backup, max_bytes).map_err(|_| primary_error)?;
                return Ok(config.migrate());
            }
            Err(error) => return Err(error),
        }
    }
    if backup.is_file() {
        return read_app_config_file(backup, max_bytes).map(AppConfig::migrate);
    }
    Ok(AppConfig::default())
}

fn normalize_default_workspace_path(app: &AppHandle, config: &mut AppConfig) {
    if config.workspace_dir.trim().is_empty() { return; }
    let configured = PathBuf::from(config.workspace_dir.trim());

    // Older builds could persist an inferred default Workspace under the
    // executable's drive, the system drive, or Tauri AppData. Those were
    // application defaults, not user-selected custom workspaces. Rebase only
    // those known legacy defaults onto the new explicitly selected root.
    let mut legacy_default_workspaces = Vec::new();
    if let Ok(volume) = legacy_executable_volume_root() {
        legacy_default_workspaces.push(volume.join("ASKOZERO_DATA").join("workspace"));
    }
    #[cfg(windows)]
    if let Some(system_drive) = std::env::var_os("SystemDrive") {
        let drive = system_drive.to_string_lossy().trim().trim_end_matches(|ch: char| ch == '\\' || ch == '/').to_string();
        if drive.len() == 2 && drive.ends_with(':') {
            legacy_default_workspaces.push(PathBuf::from(format!("{}\\ASKOZERO_DATA\\workspace", drive)));
        }
    }
    if let Some(legacy_root) = legacy_roaming_app_data_dir() {
        legacy_default_workspaces.push(legacy_root.join("workspace"));
    }

    if legacy_default_workspaces.iter().any(|legacy| same_storage_path(&configured, legacy)) {
        if let Ok(new_root) = app_data_dir(app) {
            config.workspace_dir = new_root.join("workspace").to_string_lossy().to_string();
            eprintln!("[Storage Root][LEGACY_WORKSPACE_REBASED] {}", config.workspace_dir);
        }
    }
}

fn load_config(app: &AppHandle) -> Result<AppConfig, String> {
    let path = config_path(app)?;
    let backup = path.with_extension("json.bak");
    let mut config = if path.is_file() || backup.is_file() {
        load_config_from_files(&path, &backup, qa_core::MAX_CONFIG_JSON_BYTES)?
    } else {
        // Read old settings only; never create or write an AppData directory.
        let mut legacy_config = None;
        if let Some(legacy_dir) = legacy_roaming_app_data_dir() {
            let legacy = legacy_dir.join("config").join("app_config.json");
            let legacy_backup = legacy.with_extension("json.bak");
            if legacy.is_file() || legacy_backup.is_file() {
                legacy_config = Some(load_config_from_files(&legacy, &legacy_backup, qa_core::MAX_CONFIG_JSON_BYTES)?);
            }
        }
        legacy_config.unwrap_or(load_config_from_files(&path, &backup, qa_core::MAX_CONFIG_JSON_BYTES)?)
    };
    normalize_default_workspace_path(app, &mut config);
    Ok(config)
}

#[tauri::command]
async fn record_frontend_error(
    state: State<'_, AppState>,
    kind: String,
    message: String,
) -> Result<(), String> {
    let normalized_kind = kind.trim();
    if !matches!(normalized_kind, "webview_error" | "unhandled_rejection") {
        return Err("Unsupported frontend diagnostic event".into());
    }
    let safe_message = qa_core::sanitize_diagnostic_message(&message);
    let timestamp = chrono::Utc::now().to_rfc3339();
    let id = uuid::Uuid::new_v4().simple().to_string();
    qa_core::record_runtime_event(
        &state.qa_events,
        "frontend",
        "error",
        normalized_kind,
        &safe_message,
        &timestamp,
        &id,
    ).await;
    Ok(())
}

#[tauri::command]
async fn get_app_state(app: AppHandle, state: State<'_, AppState>) -> Result<AppSnapshot, String> {
    // First launch is intentionally storage-free until the user chooses a path.
    // Do not run QA, migration, config reads or journal reads against an inferred drive.
    if selected_data_root_override()?.is_none() {
        let config = AppConfig::default();
        *state.config.write().await = config.clone();
        *state.journal_cache.lock().await = Vec::new();
        return Ok(AppSnapshot { config, journal: Vec::new() });
    }
    // Startup QA reads config, backup and chat history. Acquire both persistence
    // locks before inspecting them so diagnostics cannot catch a rename window.
    let config_io_guard = state.config_save_lock.clone().lock_owned().await;
    let history_io_guard = state.chat_history_save_lock.clone().lock_owned().await;
    let startup_app = app.clone();
    let (migration_result, qa_result, config_result, config_io_guard, history_io_guard) = tokio::task::spawn_blocking(move || {
        let migration_result = migrate_legacy_app_data(&startup_app);
        let qa_result = qa_core::run_startup_checks(&startup_app);
        let config_result = load_config(&startup_app);
        (migration_result, qa_result, config_result, config_io_guard, history_io_guard)
    }).await.map_err(|_| command_error(AppErrorCode::ReadFailed))?;
    if let Err(error) = migration_result { eprintln!("[Storage Migration] {error}"); }
    if let Err(error) = qa_result { eprintln!("[QA Core] {error}"); }
    let config = config_result?;
    *state.config.write().await = config.clone();
    // Keep config serialized until memory reflects the same committed disk state.
    drop(config_io_guard);
    drop(history_io_guard);

    // Journal loading may parse up to six 10 MiB JSONL tails. It uses the same
    // filesystem lock as append/clear and must not occupy an async worker.
    let journal_cache_guard = state.journal_cache.clone().lock_owned().await;
    let journal_app = app.clone();
    let (journal, mut journal_cache_guard) = tokio::task::spawn_blocking(move || {
        let journal = tasks::list_journal(&journal_app);
        (journal, journal_cache_guard)
    }).await.map_err(|_| command_error(AppErrorCode::ReadFailed))?;
    *journal_cache_guard = journal.clone();
    drop(journal_cache_guard);
    Ok(AppSnapshot { config, journal })
}

#[tauri::command]
async fn detach_live_workspace(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("live-workspace") {
        window.show().map_err(|error| format!("Не удалось показать окно мониторинга: {error}"))?;
        window.set_focus().map_err(|error| format!("Не удалось активировать окно мониторинга: {error}"))?;
        return Ok(());
    }

    // WebView2 window creation can deadlock when performed synchronously on
    // the command/UI thread. Build the native window on a blocking worker.
    tauri::async_runtime::spawn_blocking(move || {
        // A second invocation may race the first while the native window is
        // being created. Treat an already-registered label as success.
        if let Some(window) = app.get_webview_window("live-workspace") {
            let _ = window.show();
            let _ = window.set_focus();
            return Ok(());
        }
        let event_app = app.clone();
        let window_builder = WebviewWindowBuilder::new(
            &app,
            "live-workspace",
            WebviewUrl::App("index.html?window=live-workspace".into()),
        );
        let window_builder = match app.default_window_icon().cloned() {
            Some(icon) => window_builder
                .icon(icon)
                .map_err(|error| format!("Не удалось назначить значок окну мониторинга: {error}"))?,
            None => window_builder,
        };
        // Do not let Explorer create a taskbar button before the native BIG
        // and SMALL icons have been installed on the actual root HWND.
        let window = window_builder
        .title("ASKOZERO Live Workspace")
        .inner_size(980.0, 700.0)
        .min_inner_size(600.0, 360.0)
        .resizable(true)
        .decorations(true)
        .visible(false)
        .center()
        .build()
        .map_err(|error| format!("Не удалось создать отдельное окно мониторинга: {error}"))?;
        if let Err(error) = windows_shell::apply_taskbar_window_icons(&window) {
            eprintln!("[ASKOZERO][WINDOW_ICON] Native Live Workspace pre-show icon verification failed: {error}");
        }
        // Window event hooks belong to the created WebviewWindow, not its builder.
        window.on_window_event(move |event| {
            if matches!(event, WindowEvent::Destroyed) {
                let _ = event_app.emit("az:live-workspace-window-closed", ());
            }
        });
        window.show().map_err(|error| format!("Не удалось показать отдельное окно мониторинга: {error}"))?;
        if let Err(error) = windows_shell::apply_taskbar_window_icons(&window) {
            eprintln!("[ASKOZERO][WINDOW_ICON] Native Live Workspace post-show icon verification failed: {error}");
        }
        Ok::<(), String>(())
    })
    .await
    .map_err(|error| format!("Поток создания окна мониторинга завершился с ошибкой: {error}"))??;
    Ok(())
}

#[tauri::command]
fn close_live_workspace_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("live-workspace") {
        window.close().map_err(|error| format!("Не удалось закрыть отдельное окно мониторинга: {error}"))?;
    }
    Ok(())
}

#[tauri::command]
fn reattach_live_workspace(app: AppHandle) -> Result<(), String> {
    app.emit("az:live-workspace-reattach-request", ())
        .map_err(|error| format!("Не удалось вернуть панель в главное окно: {error}"))?;
    close_live_workspace_window(app)
}

#[tauri::command]
async fn qa_get_status(app: AppHandle, state: State<'_, AppState>) -> Result<qa_core::QaReport, String> {
    let qa_app = app.clone();
    let mut report = tokio::task::spawn_blocking(move || qa_core::latest_report(&qa_app))
        .await.map_err(|_| command_error(AppErrorCode::ReadFailed))??;
    let events = state.qa_events.lock().await.clone();
    qa_core::attach_runtime_events(&mut report, events);
    Ok(report)
}

#[tauri::command]
async fn clear_process_journal(app: AppHandle, state: State<'_, AppState>) -> Result<usize, String> {
    tasks::clear_process_journal(&app, &state).await
}

fn read_chat_history_file(path: &Path, max_bytes: usize) -> Result<Value, String> {
    let bytes = qa_core::read_file_bounded(path, max_bytes).map_err(|error| {
        let code = if error.contains("превышает безопасный лимит") {
            AppErrorCode::ResourceExhausted
        } else {
            AppErrorCode::ReadFailed
        };
        command_error(code)
    })?;
    let history = serde_json::from_slice::<Value>(&bytes)
        .map_err(|_| command_error(AppErrorCode::CorruptData))?;
    if !history.is_object() || !history.get("threads").is_some_and(Value::is_array) {
        return Err(command_error(AppErrorCode::CorruptData));
    }
    Ok(history)
}

fn load_chat_history_from_files(path: &Path, backup: &Path, max_bytes: usize) -> Result<Value, String> {
    if path.is_file() {
        match read_chat_history_file(path, max_bytes) {
            Ok(history) => return Ok(history),
            Err(primary_error) if backup.is_file() => {
                // The write path deliberately retains the last valid history as a
                // backup. Try it for corrupt/oversized primary files without
                // rewriting or deleting either source file during recovery.
                return read_chat_history_file(backup, max_bytes).map_err(|_| primary_error);
            }
            Err(error) => return Err(error),
        }
    }
    if backup.is_file() {
        return read_chat_history_file(backup, max_bytes);
    }
    Ok(serde_json::json!({"threads": [], "activeId": ""}))
}

#[tauri::command]
async fn load_chat_history(app: AppHandle, state: State<'_, AppState>) -> Result<Value, String> {
    if selected_data_root_override()?.is_none() {
        return Ok(serde_json::json!({"threads": [], "activeId": ""}));
    }
    let history_io_guard = state.chat_history_save_lock.clone().lock_owned().await;
    let data_dir = app_data_dir(&app)?;
    let database_path = data_dir.join("chats").join("history.sqlite3");
    let legacy_path = data_dir.join("chats").join("history.json");
    let backup_path = legacy_path.with_extension("json.bak");
    tokio::task::spawn_blocking(move || {
        let _history_io_guard = history_io_guard;
        let mut connection = chat_store::open_database(&database_path)
            .map_err(|error| command_error_with_detail(AppErrorCode::ReadFailed, &error))?;
        if !chat_store::legacy_import_completed(&connection)
            .map_err(|error| command_error_with_detail(AppErrorCode::ReadFailed, &error))?
        {
            // Import the previous JSON history exactly once. The source and .bak
            // are deliberately left in place until the SQLite copy is committed.
            let legacy = load_chat_history_from_files(&legacy_path, &backup_path, qa_core::MAX_CHAT_HISTORY_JSON_BYTES)?;
            chat_store::save_history(&mut connection, &legacy, qa_core::MAX_CHAT_HISTORY_JSON_BYTES)
                .map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &error))?;
            chat_store::mark_legacy_import_completed(&mut connection)
                .map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &error))?;
        }
        chat_store::load_history(&connection)
            .map_err(|error| command_error_with_detail(AppErrorCode::CorruptData, &error))
    }).await.map_err(|error| command_error_with_detail(AppErrorCode::ReadFailed, &format!("Chat database task failed: {error}")))?
}

#[tauri::command]
async fn save_chat_history(app: AppHandle, state: State<'_, AppState>, history: Value) -> Result<(), String> {
    if !history.is_object() || !history.get("threads").is_some_and(Value::is_array) {
        return Err(command_error(AppErrorCode::InvalidInput));
    }
    let history_save_guard = state.chat_history_save_lock.clone().lock_owned().await;
    let data_dir = app_data_dir(&app)?;
    let database_path = data_dir.join("chats").join("history.sqlite3");
    let legacy_path = data_dir.join("chats").join("history.json");
    let backup_path = legacy_path.with_extension("json.bak");
    tokio::task::spawn_blocking(move || {
        let _history_save_guard = history_save_guard;
        let mut connection = chat_store::open_database(&database_path)
            .map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &error))?;
        // A save may race the first load (e.g. during startup or a data-root
        // switch). Complete the legacy import before accepting a new snapshot;
        // never mark migration complete without preserving the old JSON data.
        if !chat_store::legacy_import_completed(&connection)
            .map_err(|error| command_error_with_detail(AppErrorCode::ReadFailed, &error))?
        {
            let legacy = load_chat_history_from_files(&legacy_path, &backup_path, qa_core::MAX_CHAT_HISTORY_JSON_BYTES)
                .map_err(|error| command_error_with_detail(AppErrorCode::ReadFailed, &error))?;
            chat_store::save_history(&mut connection, &legacy, qa_core::MAX_CHAT_HISTORY_JSON_BYTES)
                .map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &error))?;
            chat_store::mark_legacy_import_completed(&mut connection)
                .map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &error))?;
        }
        chat_store::save_history(&mut connection, &history, qa_core::MAX_CHAT_HISTORY_JSON_BYTES)
            .map_err(|error| {
                let code = if error.contains("лимит") || error.contains("limit") { AppErrorCode::ResourceExhausted } else { AppErrorCode::WriteFailed };
                command_error_with_detail(code, &error)
            })
    }).await.map_err(|error| command_error_with_detail(AppErrorCode::WriteFailed, &format!("Chat database task failed: {error}")))?
}

#[tauri::command]
async fn allow_media_file(app: AppHandle, state: State<'_, AppState>, path: String, workspace_dir: String) -> Result<String, String> {
    let file = PathBuf::from(path.trim()).canonicalize()
        .map_err(|e| format!("Не удалось открыть медиарезультат: {e}"))?;
    let extension = file.extension().and_then(|v| v.to_str()).unwrap_or_default().to_ascii_lowercase();
    let kind = if matches!(extension.as_str(), "mp4" | "webm" | "mov" | "m4v" | "mkv") { "video" }
        else if matches!(extension.as_str(), "wav" | "mp3" | "flac" | "ogg" | "opus" | "m4a") { "audio" }
        else { return Err(command_error(AppErrorCode::Unsupported)); };
    let config = state.config.read().await.clone();
    let roots = generated_media_roots(&app, &workspace_dir, kind, &config)?;
    if !roots.iter().any(|root| file.starts_with(root)) {
        return Err(command_error(AppErrorCode::PermissionDenied));
    }
    let metadata = std::fs::metadata(&file).map_err(|e| e.to_string())?;
    if !metadata.is_file() { return Err("Путь не указывает на файл".into()); }
    app.asset_protocol_scope().allow_file(&file)
        .map_err(|e| format!("Не удалось разрешить медиапредпросмотр: {e}"))?;
    Ok(file.to_string_lossy().to_string())
}

#[tauri::command]
async fn restart_managed_llama_profile(app: AppHandle, state: State<'_, AppState>, profile_id: String) -> Result<bool, String> {
    protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = config.profiles.iter().find(|p| p.id == profile_id)
            .ok_or_else(|| command_error(AppErrorCode::NotFound))?.clone();
        tasks::restart_managed_profile_server(&app, &state, &profile).await
    }).await
}

#[tauri::command]
async fn get_managed_llama_server_status(state: State<'_, AppState>, profile_id: String) -> Result<tasks::ManagedServerStatus, String> {
    let config = state.config.read().await.clone();
    let profile = config.profiles.iter().find(|profile| profile.id == profile_id)
        .ok_or_else(|| command_error(AppErrorCode::NotFound))?;
    tasks::managed_profile_server_status(profile, &state).await
}

#[tauri::command]
async fn start_system_monitor(app: AppHandle, state: State<'_, AppState>) -> Result<bool, String> {
    let mut worker_slot = state.system_monitor_worker.lock().await;
    if let Some(child) = worker_slot.as_mut() {
        match child.try_wait() {
            Ok(None) => return Ok(false),
            Ok(Some(_)) | Err(_) => { worker_slot.take(); }
        }
    }

    let config = state.config.read().await.clone();
    let python = if config.python_executable.trim().is_empty() { "python" } else { config.python_executable.trim() };
    let (program, prefix_args) = tasks::worker_command_parts(&app, python)?;
    let mut command = Command::new(program);
    command.args(prefix_args).arg("monitor")
        .arg("--interval").arg("1.0")
        .arg("--gpu-interval").arg("5.0")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let mut child = command.spawn().map_err(|error| command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string()))?;
    let pid = child.id();
    let stdout = child.stdout.take().ok_or_else(|| command_error(AppErrorCode::ProcessFailed))?;
    *worker_slot = Some(child);
    drop(worker_slot);

    let app_monitor = app.clone();
    let worker_state = state.system_monitor_worker.clone();
    tokio::spawn(async move {
        let mut reader = BufReader::new(stdout);
        let mut line = String::new();
        let mut stream_failure: Option<String> = None;
        loop {
            line.clear();
            let read = match tokio::time::timeout(Duration::from_secs(8), reader.read_line(&mut line)).await {
                Ok(Ok(0)) => break,
                Ok(Ok(count)) => count,
                Ok(Err(error)) => { stream_failure = Some(format!("System monitor output read failed: {error}")); break; }
                Err(_) => { stream_failure = Some("System monitor stopped sending telemetry for 8 seconds; worker was stopped.".to_string()); break; }
            };
            if read == 0 || line.len() > 256 * 1024 { continue; }
            let Ok(value) = serde_json::from_str::<Value>(line.trim()) else { continue; };
            if !worker_protocol::is_v1_envelope(&value, None) { continue; }
            match value.get("type").and_then(Value::as_str) {
                Some("system_metrics") => { let _ = app_monitor.emit("az:system-metrics", value); }
                Some("error") => {
                    let _ = app_monitor.emit("az:system-monitor-error", json!({
                        "errorCode": value.get("errorCode").and_then(Value::as_str).unwrap_or("unknown"),
                        "message": value.get("message").and_then(Value::as_str).unwrap_or("System monitor worker failed")
                    }));
                }
                _ => {}
            }
        }
        let mut slot = worker_state.lock().await;
        if slot.as_ref().and_then(|child| child.id()) == pid {
            if let Some(mut child) = slot.take() {
                // A silent or broken telemetry pipe must not leave a hidden worker
                // consuming CPU in the background. Normal EOF is already exited.
                if child.try_wait().ok().flatten().is_none() {
                    let _ = child.kill().await;
                }
                let _ = child.wait().await;
            }
        }
        drop(slot);
        if let Some(message) = stream_failure {
            let _ = app_monitor.emit("az:system-monitor-error", json!({
                "errorCode": "process_failed", "message": message
            }));
        }
        let _ = app_monitor.emit("az:system-monitor-stopped", json!({"pid": pid}));
    });
    Ok(true)
}

#[tauri::command]
async fn stop_system_monitor(state: State<'_, AppState>) -> Result<bool, String> {
    let Some(mut child) = state.system_monitor_worker.lock().await.take() else { return Ok(false); };
    if child.try_wait().map_err(|error| command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string()))?.is_none() {
        child.kill().await.map_err(|error| command_error_with_detail(AppErrorCode::ProcessFailed, &error.to_string()))?;
    }
    let _ = child.wait().await;
    Ok(true)
}

#[tauri::command]
async fn start_managed_llama_profile(app: AppHandle, state: State<'_, AppState>, profile_id: String) -> Result<tasks::ManagedServerStatus, String> {
    protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = config.profiles.iter().find(|profile| profile.id == profile_id)
            .ok_or_else(|| command_error(AppErrorCode::NotFound))?.clone();
        tasks::start_managed_profile_server(&app, &state, &profile).await
    }).await
}

#[tauri::command]
async fn stop_managed_llama_profile(app: AppHandle, state: State<'_, AppState>, profile_id: String) -> Result<tasks::ManagedServerStatus, String> {
    protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = config.profiles.iter().find(|profile| profile.id == profile_id)
            .ok_or_else(|| command_error(AppErrorCode::NotFound))?.clone();
        tasks::stop_managed_profile_server(&app, &state, &profile).await
    }).await
}

fn render_speech_arguments(
    template_json: &str,
    replacements: &[(&str, String)],
    component_label: &str,
) -> Result<Vec<String>, String> {
    const MAX_TEMPLATE_BYTES: usize = 32 * 1024;
    const MAX_ARGUMENTS: usize = 128;
    const MAX_ARGUMENT_CHARS: usize = 4096;
    if template_json.trim().is_empty() {
        return Err(format!("Для {component_label} задайте JSON-массив аргументов командной строки."));
    }
    if template_json.len() > MAX_TEMPLATE_BYTES {
        return Err(format!("Шаблон аргументов {component_label} превышает допустимый размер."));
    }
    let raw: Vec<String> = serde_json::from_str(template_json)
        .map_err(|_| format!("Шаблон аргументов {component_label} должен быть JSON-массивом строк."))?;
    if raw.is_empty() || raw.len() > MAX_ARGUMENTS {
        return Err(format!("Шаблон аргументов {component_label} должен содержать от 1 до {MAX_ARGUMENTS} элементов."));
    }

    let mut rendered = Vec::with_capacity(raw.len());
    for raw_argument in raw {
        if raw_argument.len() > MAX_ARGUMENT_CHARS || raw_argument.contains('\0') {
            return Err(format!("Один из аргументов {component_label} слишком длинный или содержит недопустимый символ."));
        }
        if raw_argument == "{speaker}" && replacements.iter().find(|(key, _)| *key == "speaker").is_some_and(|(_, value)| value.trim().is_empty()) {
            // Treat a speaker option/value pair as optional when the user has
            // not selected a speaker ID.
            if rendered.last().is_some_and(|previous: &String| previous.starts_with('-')) {
                rendered.pop();
            }
            continue;
        }
        let mut argument = raw_argument;
        for (key, value) in replacements {
            argument = argument.replace(&format!("{{{key}}}"), value);
        }
        if argument.contains('{') || argument.contains('}') {
            return Err(format!("Шаблон {component_label} содержит неизвестный параметр в фигурных скобках."));
        }
        rendered.push(argument);
    }
    if rendered.is_empty() {
        return Err(format!("Шаблон аргументов {component_label} не содержит командных параметров."));
    }
    Ok(rendered)
}

#[tauri::command]
async fn check_speech_recognition_setup(
    recognition_executable: String,
    recognition_model_path: String,
    recognition_arguments_json: String,
) -> Result<String, String> {
    let executable = PathBuf::from(recognition_executable.trim()).canonicalize()
        .map_err(|e| format!("Не удалось найти выбранный исполняемый файл распознавания речи: {e}"))?;
    if !executable.is_file() { return Err("Путь компонента распознавания речи не указывает на исполняемый файл".into()); }
    let model = PathBuf::from(recognition_model_path.trim()).canonicalize()
        .map_err(|e| format!("Не удалось найти файл модели распознавания речи: {e}"))?;
    if !model.is_file() { return Err("Файл модели распознавания речи не найден".into()); }
    let _arguments = render_speech_arguments(
        &recognition_arguments_json,
        &[
            ("model", model.to_string_lossy().to_string()),
            ("input", "<input.wav>".into()),
            ("output", "<transcript.txt>".into()),
            ("outputPrefix", "<transcript>".into()),
            ("language", "auto".into()),
            ("threads", "1".into()),
        ],
        "компонента распознавания речи",
    )?;
    Ok("Пути к компоненту и модели найдены, JSON-шаблон аргументов корректен. Совместимость с реальным аудио подтвердится при первом распознавании.".into())
}

const MAX_AUDIO_UPLOAD_BYTES: usize = 64 * 1024 * 1024;
const MAX_AUDIO_BASE64_CHARS: usize = ((MAX_AUDIO_UPLOAD_BYTES + 2) / 3) * 4;

/// Removes an operation's temporary output even when a subprocess, write or read fails.
struct TemporaryFileCleanup {
    path: PathBuf,
}

impl TemporaryFileCleanup {
    fn new(path: PathBuf) -> Self { Self { path } }
}

impl Drop for TemporaryFileCleanup {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

fn validate_audio_base64_size(encoded_len: usize) -> Result<(), String> {
    if encoded_len > MAX_AUDIO_BASE64_CHARS {
        return Err("Запись слишком велика для одного запроса распознавания. Разбейте её на более короткие фрагменты.".into());
    }
    Ok(())
}

#[derive(Debug, Clone, Copy)]
struct AudioInputDiagnostics {
    sample_rate: u32,
    channels: u16,
    bits_per_sample: u16,
    duration_seconds: f64,
    peak: f64,
    rms: f64,
    sample_count: usize,
}

/// Inspect the PCM WAV generated by the frontend without retaining or logging
/// the user's audio. These metrics help distinguish a silent capture from an
/// incompatible CLI argument/output contract.
fn inspect_pcm_wav(wav: &[u8]) -> Result<AudioInputDiagnostics, String> {
    if wav.len() < 44 || &wav[0..4] != b"RIFF" || &wav[8..12] != b"WAVE" || &wav[12..16] != b"fmt " || &wav[36..40] != b"data" {
        return Err("Аудиозапись имеет неподдерживаемую структуру WAV".into());
    }
    let audio_format = u16::from_le_bytes([wav[20], wav[21]]);
    let channels = u16::from_le_bytes([wav[22], wav[23]]);
    let sample_rate = u32::from_le_bytes([wav[24], wav[25], wav[26], wav[27]]);
    let bits_per_sample = u16::from_le_bytes([wav[34], wav[35]]);
    let data_bytes = u32::from_le_bytes([wav[40], wav[41], wav[42], wav[43]]) as usize;
    if audio_format != 1 || channels == 0 || bits_per_sample != 16 || data_bytes > wav.len().saturating_sub(44) || data_bytes % 2 != 0 {
        return Err("Аудиозапись должна содержать корректный PCM WAV с 16-битными отсчётами".into());
    }
    let samples = wav[44..44 + data_bytes].chunks_exact(2).map(|pair| i16::from_le_bytes([pair[0], pair[1]]) as f64 / 32768.0);
    let mut peak: f64 = 0.0;
    let mut sum_squares = 0.0;
    let mut sample_count = 0usize;
    for sample in samples {
        peak = peak.max(sample.abs());
        sum_squares += sample * sample;
        sample_count += 1;
    }
    let duration_seconds = if sample_rate == 0 || channels == 0 { 0.0 } else { sample_count as f64 / sample_rate as f64 / channels as f64 };
    let rms = if sample_count == 0 { 0.0 } else { (sum_squares / sample_count as f64).sqrt() };
    Ok(AudioInputDiagnostics { sample_rate, channels, bits_per_sample, duration_seconds, peak, rms, sample_count })
}

fn choose_transcription_output(file_bytes: Option<Vec<u8>>, stdout: Vec<u8>) -> (Vec<u8>, &'static str) {
    if let Some(bytes) = file_bytes.filter(|bytes| !bytes.iter().all(u8::is_ascii_whitespace)) {
        return (bytes, "output_file");
    }
    if !stdout.iter().all(u8::is_ascii_whitespace) {
        return (stdout, "stdout");
    }
    (Vec::new(), "empty")
}

async fn transcribe_audio_inner(
    app: &AppHandle,
    wav_base64: String,
    recognition_executable: String,
    recognition_model_path: String,
    recognition_arguments_json: String,
    language: String,
    threads: u32,
) -> Result<String, String> {
    let encoded_audio = wav_base64.trim();
    // Reject oversized payloads before allocating a second, decoded copy in memory.
    validate_audio_base64_size(encoded_audio.len())?;
    let executable = PathBuf::from(recognition_executable.trim()).canonicalize()
        .map_err(|e| format!("Не удалось найти выбранный исполняемый файл распознавания речи: {e}"))?;
    if !executable.is_file() { return Err("Путь компонента распознавания речи не указывает на исполняемый файл".into()); }
    let model = PathBuf::from(recognition_model_path.trim()).canonicalize()
        .map_err(|e| format!("Не удалось найти файл модели распознавания речи: {e}"))?;
    if !model.is_file() { return Err("Путь к файлу модели выбранного компонента распознавания речи не указывает на файл".into()); }
    let wav = base64::engine::general_purpose::STANDARD.decode(encoded_audio)
        .map_err(|e| format!("Не удалось декодировать запись микрофона: {e}"))?;
    if wav.len() < 44 || &wav[0..4] != b"RIFF" || &wav[8..12] != b"WAVE" {
        return Err("Полученная запись не является корректным WAV-файлом".into());
    }
    let audio_diagnostics = inspect_pcm_wav(&wav)?;
    if audio_diagnostics.sample_count == 0 || audio_diagnostics.duration_seconds <= 0.0 {
        return Err("Запись микрофона не содержит аудиосэмплов. Проверьте устройство ввода и повторите запись.".into());
    }
    // Keep the decoded-size check as a second line of defence against malformed encodings.
    if wav.len() > MAX_AUDIO_UPLOAD_BYTES {
        return Err("Запись слишком велика для одного запроса распознавания. Разбейте её на более короткие фрагменты.".into());
    }
    let temp_dir = app_data_dir(app)?.join("voice-temp");
    std::fs::create_dir_all(&temp_dir).map_err(|e| format!("Не удалось создать временную папку аудио: {e}"))?;
    let job_id = Uuid::new_v4().simple().to_string();
    let wav_path = temp_dir.join(format!("{job_id}.wav"));
    let output_prefix = temp_dir.join(format!("{job_id}-transcript"));
    let output_text = output_prefix.with_extension("txt");
    let _wav_cleanup = TemporaryFileCleanup::new(wav_path.clone());
    let _transcript_cleanup = TemporaryFileCleanup::new(output_text.clone());
    tokio::fs::write(&wav_path, &wav).await.map_err(|e| format!("Не удалось сохранить аудиозапись: {e}"))?;

    let lang = if language.trim().is_empty() { "auto" } else { language.trim() };
    if !lang.eq_ignore_ascii_case("auto") && (!lang.chars().all(|c| c.is_ascii_alphabetic()) || lang.len() > 8) {
        let _ = tokio::fs::remove_file(&wav_path).await;
        return Err("Указан некорректный код языка для выбранного компонента распознавания речи".into());
    }
    let args = render_speech_arguments(
        &recognition_arguments_json,
        &[
            ("model", model.to_string_lossy().to_string()),
            ("input", wav_path.to_string_lossy().to_string()),
            ("output", output_text.to_string_lossy().to_string()),
            ("outputPrefix", output_prefix.to_string_lossy().to_string()),
            ("language", lang.to_string()),
            ("threads", threads.clamp(1, 64).to_string()),
        ],
        "компонента распознавания речи",
    )?;
    let mut command = Command::new(&executable);
    command.args(args);
    command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let child = command.spawn().map_err(|error| {
        let _ = std::fs::remove_file(&output_text);
        format!("Не удалось запустить выбранный компонент распознавания речи: {error}")
    })?;
    let process_result = tokio::time::timeout(
        Duration::from_secs(600),
        tasks::wait_for_process_output_capped_with_file_limit(
            child, 1024 * 1024, 256 * 1024, "компонент распознавания речи", &output_text, 4 * 1024 * 1024,
        ),
    ).await;
    let _ = tokio::fs::remove_file(&wav_path).await;
    let output = match process_result {
        Err(_) => {
            let _ = tokio::fs::remove_file(&output_text).await;
            return Err("Обработка записи выбранным компонентом распознавания речи превысила 10 минут и была остановлена. Попробуйте более короткую запись или модель меньшего размера.".into());
        }
        Ok(Err(error)) => {
            let _ = tokio::fs::remove_file(&output_text).await;
            return Err(format!("Не удалось прочитать результат компонента распознавания речи: {error}"));
        }
        Ok(Ok(output)) => output,
    };
    if !output.status.success() {
        let _ = tokio::fs::remove_file(&output_text).await;
        let stderr_detail = if output.stderr_exceeded {
            "stderr не менее 262144 байт; содержимое скрыто".to_string()
        } else {
            format!("stderr {} байт; содержимое скрыто, чтобы не записывать возможный текст распознавания в журнал", output.stderr.len())
        };
        return Err(format!("Компонент распознавания речи завершился с ошибкой ({}): {}", output.status, stderr_detail));
    }
    const MAX_TRANSCRIPT_BYTES: usize = 4 * 1024 * 1024;
    let file_bytes = match read_file_capped(&output_text, MAX_TRANSCRIPT_BYTES, "транскрипции компонента распознавания речи").await {
        Ok(value) => Some(value),
        Err(_error) if !output_text.exists() => None,
        Err(error) => {
            let _ = tokio::fs::remove_file(&output_text).await;
            return Err(error);
        }
    };
    let file_output_bytes = file_bytes.as_ref().map_or(0, Vec::len);
    let stdout_bytes = if output.stdout_exceeded { Vec::new() } else { output.stdout.clone() };
    let (transcript_bytes, transcript_source) = choose_transcription_output(file_bytes, stdout_bytes);
    let _ = tokio::fs::remove_file(&output_text).await;
    if transcript_bytes.is_empty() {
        let stderr_detail = if output.stderr_exceeded {
            "stderr: не менее 262144 байт (содержимое скрыто)".to_string()
        } else {
            format!("stderr: {} байт (содержимое не записывается в журнал)", output.stderr.len())
        };
        let stdout_detail = if output.stdout_exceeded { ">=1048576 (лимит вывода)".to_string() } else { output.stdout.len().to_string() };
        return Err(format!(
            "Компонент завершился успешно (exit=0), но не вернул текст: output-файл={} байт, stdout={} байт; WAV={:.2} с, {} Гц, {} канал(а), {} бит, peak={:.4}, RMS={:.4}. Источник результата не определён; проверьте аргументы CLI и способ вывода транскрипции. {stderr_detail}",
            file_output_bytes, stdout_detail, audio_diagnostics.duration_seconds, audio_diagnostics.sample_rate, audio_diagnostics.channels, audio_diagnostics.bits_per_sample, audio_diagnostics.peak, audio_diagnostics.rms
        ));
    }
    let transcript = String::from_utf8(transcript_bytes)
        .map_err(|error| format!("Текст распознавания содержит некорректный UTF-8: {error}"))?;
    let result = transcript.trim().to_string();
    if result.is_empty() {
        return Err(format!("Компонент вернул пустой текст (источник: {transcript_source}); проверьте язык, уровень сигнала и параметры выбранной модели."));
    }
    Ok(result)

}

#[tauri::command]
async fn transcribe_audio(
    app: AppHandle,
    state: State<'_, AppState>,
    wav_base64: String,
    recognition_executable: String,
    recognition_model_path: String,
    recognition_arguments_json: String,
    language: String,
    threads: u32,
) -> Result<String, String> {
    tasks::record_event(&app, &state, "voice", "info", "running", "Начато распознавание голосового сообщения через выбранный компонент.").await;
    let result = transcribe_audio_inner(&app, wav_base64, recognition_executable, recognition_model_path, recognition_arguments_json, language, threads).await;
    match &result {
        Ok(text) => tasks::record_event(&app, &state, "voice", "success", "completed", format!("выбранный компонент распознал голосовое сообщение ({} символов).", text.chars().count())).await,
        Err(error) => tasks::record_event(&app, &state, "voice", "error", "failed", format!("Ошибка распознавания речи: {error}")).await,
    }
    result
}
#[tauri::command]
async fn synthesize_speech(
    app: AppHandle,
    state: State<'_, AppState>,
    text: String,
    synthesis_executable: String,
    synthesis_model_path: String,
    synthesis_arguments_json: String,
    speaker: String,
    length_scale: f64,
) -> Result<String, String> {
    let clean = text.trim();
    if clean.is_empty() { return Err("Введите текст для озвучивания".into()); }
    if clean.chars().count() > 12000 { return Err("Для одной операции доступно не более 12 000 символов".into()); }
    let executable = PathBuf::from(synthesis_executable.trim()).canonicalize()
        .map_err(|e| format!("Не найден исполняемый файл выбранного компонента синтеза речи: {e}"))?;
    let model = PathBuf::from(synthesis_model_path.trim()).canonicalize()
        .map_err(|e| format!("Не найдена модель выбранного компонента синтеза речи: {e}"))?;
    if !executable.is_file() || !model.is_file() { return Err("Укажите существующий исполняемый файл и совместимый файл модели выбранного компонента синтеза речи".into()); }
    let temp_dir = app_data_dir(&app)?.join("voice-temp");
    tokio::fs::create_dir_all(&temp_dir).await.map_err(|e| e.to_string())?;
    let output_path = temp_dir.join(format!("tts-{}.wav", Uuid::new_v4().simple()));
    let _output_cleanup = TemporaryFileCleanup::new(output_path.clone());
    let text_is_argument = synthesis_arguments_json.contains("{text}");
    let args = render_speech_arguments(
        &synthesis_arguments_json,
        &[
            ("model", model.to_string_lossy().to_string()),
            ("output", output_path.to_string_lossy().to_string()),
            ("speaker", speaker.trim().to_string()),
            ("speed", length_scale.clamp(0.25, 4.0).to_string()),
            ("text", clean.to_string()),
        ],
        "компонента синтеза речи",
    )?;
    let mut command = Command::new(&executable);
    command.args(args);
    // Engines may accept text as a command argument ({text}) or from stdin.
    command.stdin(if text_is_argument { Stdio::null() } else { Stdio::piped() })
        .stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let mut child = command.spawn().map_err(|e| format!("Не удалось запустить компонент синтеза речи: {e}"))?;
    let stdin = child.stdin.take();
    // Drain output while feeding stdin-based engines; argument-based engines
    // receive text via {text} and have no stdin pipe to fill.
    let process = tasks::wait_for_process_output_capped_with_file_limit(
        child, 0, 256 * 1024, "компонент синтеза речи", &output_path, 48 * 1024 * 1024,
    );
    let write_input = async move {
        if let Some(mut stdin) = stdin {
            stdin.write_all(clean.as_bytes()).await
                .map_err(|e| format!("Не удалось передать текст компоненту синтеза речи: {e}"))?;
            stdin.write_all(b"\n").await
                .map_err(|e| format!("Не удалось завершить передачу текста компоненту синтеза речи: {e}"))?;
        }
        Ok::<(), String>(())
    };
    let output = tokio::time::timeout(Duration::from_secs(180), async {
        let (write_result, process_result) = tokio::join!(write_input, process);
        write_result?;
        process_result
    }).await.map_err(|_| "Озвучивание превысило 3 минуты; зависший процесс остановлен".to_string())?
        .map_err(|e| format!("Не удалось получить результат компонента синтеза речи: {e}"))?;
    if !output.status.success() {
        let _ = tokio::fs::remove_file(&output_path).await;
        let truncated = if output.stderr_exceeded { " [stderr truncated after 256 KiB]" } else { "" };
        return Err(format!("Компонент синтеза речи завершился с кодом {:?}: {}{}", output.status.code(), String::from_utf8_lossy(&output.stderr).chars().take(1200).collect::<String>(), truncated));
    }
    const MAX_TTS_WAV_BYTES: usize = 48 * 1024 * 1024;
    let wav = read_file_capped(&output_path, MAX_TTS_WAV_BYTES, "WAV-файла компонента синтеза речи").await?;
    let _ = tokio::fs::remove_file(&output_path).await;
    if wav.len() < 44 || &wav[0..4] != b"RIFF" || &wav[8..12] != b"WAVE" { return Err("Компонент синтеза речи создал файл, который не является корректным WAV".into()); }
    let riff_payload_size = u32::from_le_bytes([wav[4], wav[5], wav[6], wav[7]]) as usize;
    if riff_payload_size.checked_add(8) != Some(wav.len()) {
        return Err("Компонент синтеза речи создал WAV-файл с некорректной длиной RIFF".into());
    }
    tasks::record_event(&app, &state, "voice", "success", "completed", format!("выбранный компонент озвучил текст ({} символов, голос: {}).", clean.chars().count(), if speaker.trim().is_empty() { "по умолчанию" } else { speaker.trim() })).await;
    Ok(format!("data:audio/wav;base64,{}", base64::engine::general_purpose::STANDARD.encode(wav)))
}

pub(crate) fn endpoint_is_loopback(url: &url::Url) -> bool {
    match url.host() {
        Some(url::Host::Ipv4(address)) => address.is_loopback(),
        Some(url::Host::Ipv6(address)) => address.is_loopback(),
        Some(url::Host::Domain(host)) => {
            host.eq_ignore_ascii_case("localhost")
                || host.to_ascii_lowercase().ends_with(".localhost")
        }
        None => false,
    }
}

fn validate_remote_http(label: &str, value: &str, explicitly_allowed: bool) -> Result<(), String> {
    if value.trim().is_empty() { return Ok(()); }
    let parsed = url::Url::parse(value.trim()).map_err(|e| format!("Некорректный URL {label}: {e}"))?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return Err(format!("URL {label} должен использовать HTTP или HTTPS."));
    }
    if parsed.scheme() == "http" && !endpoint_is_loopback(&parsed) && !explicitly_allowed {
        return Err(format!("Для удалённого сервера {label} требуется HTTPS. Обычный HTTP передаёт запросы без шифрования; разрешить его можно только отдельным подтверждением в настройках."));
    }
    Ok(())
}

#[tauri::command]
async fn save_app_config(app: AppHandle, state: State<'_, AppState>, config: AppConfig) -> Result<(), String> {
    if config.version == 0 { return Err("Неверная версия конфигурации".into()); }
    let config_save_guard = state.config_save_lock.clone().lock_owned().await;
    let mut profile_ids = std::collections::HashSet::new();
    let mut llama_endpoints = std::collections::HashSet::new();
    let supported_providers = model_hub::SUPPORTED_PROVIDER_IDS;
    for profile in &config.profiles {
        if profile.id.trim().is_empty() || profile.name.trim().is_empty() { return Err("У каждой модели должны быть ID и название".into()); }
        if profile.enabled && profile.base_url.trim().is_empty() { return Err(format!("Для включённого профиля «{}» укажите URL", profile.name)); }
        if !profile_ids.insert(profile.id.trim().to_string()) { return Err(format!("Повторяется ID профиля: {}", profile.id)); }
        if !supported_providers.contains(&profile.provider_id.to_lowercase().as_str()) {
            return Err(format!("Неизвестный тип провайдера у профиля {}: {}", profile.name, profile.provider_id));
        }
        if !["auto", "openai_compatible", "ollama_native"].contains(&profile.api_protocol.to_ascii_lowercase().as_str()) {
            return Err(format!("Неизвестный API-протокол у профиля {}: {}", profile.name, profile.api_protocol));
        }
        if !profile.base_url.trim().is_empty() {
            validate_remote_http(&format!("профиля {}", profile.name), &profile.base_url, profile.allow_insecure_http)?;
            let normalized = model_hub::normalize_base_url(&profile.base_url)?;
            if profile.provider_id.eq_ignore_ascii_case("llama_cpp") {
                let binding = format!("{}|{}", normalized.to_lowercase(), profile.model.trim().to_lowercase());
                if !llama_endpoints.insert(binding) {
                    return Err("Повторяется связка llama.cpp endpoint + модель. Для нескольких моделей одного сервера укажите разные model ID.".into());
                }
            }
        }
        if !(256..=262_144).contains(&profile.context_length) {
            return Err(format!("Контекст профиля {} должен быть в диапазоне 256–262144 токенов", profile.name));
        }
        if !(-1..=512).contains(&profile.gpu_layers) { return Err(format!("GPU Layers у профиля {} должен быть -1 (авто) или числом от 0 до 512", profile.name)); }
        if profile.threads > 512 || profile.threads_batch > 512 { return Err(format!("Число CPU-потоков у профиля {} должно быть 0 (авто) или не более 512", profile.name)); }
        if profile.batch_size > 8192 || profile.ubatch_size > 8192 { return Err(format!("Размер batch/microbatch у профиля {} должен быть 0 (авто) или не более 8192", profile.name)); }
        if profile.batch_size > 0 && profile.ubatch_size > profile.batch_size { return Err(format!("Microbatch у профиля {} не может быть больше batch", profile.name)); }
        if profile.cpu_moe_layers > 512 { return Err(format!("Число MoE-слоёв CPU у профиля {} не должно превышать 512", profile.name)); }
        if profile.moe_cache_mib > 131_072 { return Err(format!("Кэш MoE у профиля {} не должен превышать 131072 МиБ", profile.name)); }
        if !["auto", "on", "off"].contains(&profile.flash_attention.as_str()) { return Err(format!("Некорректный режим Flash Attention у профиля {}", profile.name)); }
        let cache_types = ["f32", "f16", "bf16", "f8_e4m3", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1"];
        if !cache_types.contains(&profile.kv_cache_type_k.as_str()) || !cache_types.contains(&profile.kv_cache_type_v.as_str()) { return Err(format!("Неподдерживаемый тип KV-cache у профиля {}", profile.name)); }
        if !["auto", "mmap", "none", "mlock", "mmap+mlock", "dio"].contains(&profile.load_mode.as_str()) { return Err(format!("Некорректный режим загрузки модели у профиля {}", profile.name)); }
        if profile.cpu_moe && profile.cpu_moe_layers > 0 { return Err(format!("Для профиля {} нельзя одновременно включать все MoE-эксперты на CPU и задавать число слоёв", profile.name)); }
    }
    validate_remote_http("workflow server", &config.video.base_url, config.video.allow_insecure_http)?;
    let config_file = config_path(&app)?;
    let config_to_persist = config.clone();
    let (write_result, config_save_guard) = tokio::task::spawn_blocking(move || {
        let previous_is_valid = read_app_config_file(&config_file, qa_core::MAX_CONFIG_JSON_BYTES).is_ok();
        let result = write_json_atomic(&config_file, &config_to_persist, qa_core::MAX_CONFIG_JSON_BYTES, previous_is_valid);
        (result, config_save_guard)
    }).await.map_err(|_| command_error(AppErrorCode::WriteFailed))?;
    write_result?;
    *state.config.write().await = config;
    drop(config_save_guard);
    Ok(())
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct StorageLocation {
    id: String,
    path: String,
    exists: bool,
    is_workspace_root: bool,
    bytes: u64,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct StorageInfo {
    root: String,
    locations: Vec<StorageLocation>,
    cache_exists: bool,
    cache_bytes: u64,
}

const MAX_STORAGE_SCAN_ENTRIES: usize = 100_000;
const MAX_STORAGE_SCAN_DEPTH: usize = 64;
const MAX_STORAGE_SCAN_DURATION: Duration = Duration::from_secs(15);

struct StorageScanBudget {
    entries_examined: usize,
    max_entries: usize,
    deadline: Instant,
}

impl StorageScanBudget {
    fn new(max_entries: usize, max_duration: Duration) -> Self {
        Self { entries_examined: 0, max_entries, deadline: Instant::now() + max_duration }
    }

    fn ensure_time(&self) -> Result<(), String> {
        if Instant::now() >= self.deadline { return Err(command_error(AppErrorCode::Timeout)); }
        Ok(())
    }

    fn visit(&mut self) -> Result<(), String> {
        self.ensure_time()?;
        if self.entries_examined >= self.max_entries {
            return Err(command_error(AppErrorCode::ScanLimitExceeded));
        }
        self.entries_examined += 1;
        Ok(())
    }
}

/// Count file sizes without following symlinks or using recursive Rust calls.
/// A shared budget caps the complete Storage page scan across all locations.
fn storage_path_size(path: &Path, budget: &mut StorageScanBudget) -> Result<u64, String> {
    let metadata = match std::fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(0),
        Err(_) => return Err(command_error(AppErrorCode::ReadFailed)),
    };
    if metadata.file_type().is_symlink() || metadata.is_file() { return Ok(metadata.len()); }
    if !metadata.is_dir() { return Ok(0); }

    let mut total = 0u64;
    let mut pending = vec![(path.to_path_buf(), 0usize)];
    while let Some((directory, depth)) = pending.pop() {
        if depth >= MAX_STORAGE_SCAN_DEPTH {
            return Err(command_error(AppErrorCode::ScanLimitExceeded));
        }
        budget.ensure_time()?;
        let entries = std::fs::read_dir(&directory).map_err(|_| command_error(AppErrorCode::ReadFailed))?;
        budget.ensure_time()?;
        for entry in entries {
            budget.visit()?;
            let entry = entry.map_err(|_| command_error(AppErrorCode::ReadFailed))?;
            let item_path = entry.path();
            let metadata = std::fs::symlink_metadata(&item_path)
                .map_err(|_| command_error(AppErrorCode::ReadFailed))?;
            if metadata.file_type().is_symlink() || metadata.is_file() {
                total = total.saturating_add(metadata.len());
            } else if metadata.is_dir() {
                if depth + 1 >= MAX_STORAGE_SCAN_DEPTH {
                    return Err(command_error(AppErrorCode::ScanLimitExceeded));
                }
                pending.push((item_path, depth + 1));
            }
        }
    }
    budget.ensure_time()?;
    Ok(total)
}

fn storage_info_for(app: &AppHandle, workspace: &Path) -> Result<StorageInfo, String> {
    let app_data = app_data_dir(app)?;
    let cache = workspace.join("Cache");
    let mut budget = StorageScanBudget::new(MAX_STORAGE_SCAN_ENTRIES, MAX_STORAGE_SCAN_DURATION);
    // Stable identifiers cross the Tauri boundary; display labels belong to
    // the frontend locale catalog and must never be used for program logic.
    let candidates: [(&str, PathBuf, bool); 13] = [
        ("workspace_root", workspace.to_path_buf(), true),
        ("images", workspace.join("Images"), false),
        ("videos", workspace.join("Videos"), false),
        ("audio", workspace.join("Audio"), false),
        ("models", workspace.join("Models"), false),
        ("voice_data", workspace.join("Voice"), false),
        ("datasets", workspace.join("Training").join("Datasets"), false),
        ("training_checkpoints", workspace.join("Training").join("Checkpoints"), false),
        ("exports", workspace.join("Exports"), false),
        ("cache", cache.clone(), false),
        ("configurations", app_data.join("config"), false),
        ("chat_history", app_data.join("chats"), false),
        ("process_logs", app_data.join("logs"), false),
    ];
    let mut locations = Vec::with_capacity(candidates.len());
    let mut cache_bytes = 0u64;
    for (id, path, is_workspace_root) in candidates {
        let exists = path.exists();
        let bytes = if is_workspace_root { 0 } else { storage_path_size(&path, &mut budget)? };
        if id == "cache" { cache_bytes = bytes; }
        locations.push(StorageLocation {
            id: id.to_string(), exists, is_workspace_root, bytes,
            path: path.to_string_lossy().to_string(),
        });
    }
    Ok(StorageInfo { root: workspace.to_string_lossy().to_string(), cache_exists: cache.is_dir(), cache_bytes, locations })
}

#[cfg(test)]
mod storage_scan_tests {
    use super::{storage_path_size, StorageScanBudget};
    use std::{fs, time::Duration};
    use uuid::Uuid;

    #[test]
    fn storage_size_uses_iterative_scan_and_counts_nested_files() {
        let root = std::env::temp_dir().join(format!("askozero-storage-scan-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(root.join("nested").join("deep")).unwrap();
        fs::write(root.join("one.bin"), b"12345").unwrap();
        fs::write(root.join("nested").join("two.bin"), b"1234567").unwrap();
        fs::write(root.join("nested").join("deep").join("three.bin"), b"123").unwrap();
        let mut budget = StorageScanBudget::new(100, Duration::from_secs(2));
        assert_eq!(storage_path_size(&root, &mut budget).unwrap(), 15);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn storage_size_fails_explicitly_when_entry_budget_is_exceeded() {
        let root = std::env::temp_dir().join(format!("askozero-storage-budget-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("one.bin"), b"1").unwrap();
        fs::write(root.join("two.bin"), b"2").unwrap();
        let mut budget = StorageScanBudget::new(1, Duration::from_secs(2));
        assert!(storage_path_size(&root, &mut budget).is_err());
        fs::remove_dir_all(root).unwrap();
    }
}

fn configured_workspace(app: &AppHandle, configured: &str) -> Result<PathBuf, String> {
    if !configured.trim().is_empty() {
        let raw = PathBuf::from(configured.trim());
        #[cfg(windows)]
        let expanded = {
            let value = raw.to_string_lossy();
            if value == "~" || value.starts_with("~\\") || value.starts_with("~/") {
                std::env::var_os("USERPROFILE").or_else(|| std::env::var_os("HOME"))
                    .map(PathBuf::from).unwrap_or_default()
                    .join(value.trim_start_matches("~\\").trim_start_matches("~/"))
            } else { raw.clone() }
        };
        #[cfg(not(windows))]
        let expanded = {
            let value = raw.to_string_lossy();
            if value == "~" || value.starts_with("~/") {
                std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default()
                    .join(value.trim_start_matches("~/"))
            } else { raw.clone() }
        };
        return Ok(expanded);
    }
    Ok(app_data_dir(app)?.join("workspace"))
}

fn remove_cache_contents(path: &Path) -> Result<(), String> {
    let root_metadata = match std::fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(error) => return Err(format!("Не удалось проверить папку кэша: {error}")),
    };
    if root_metadata.file_type().is_symlink() {
        return Err("Папка Cache не должна быть символической ссылкой: очистка остановлена для защиты внешних данных.".into());
    }
    if !root_metadata.is_dir() { return Err("Путь Cache существует, но не является каталогом.".into()); }
    let entries = std::fs::read_dir(path).map_err(|e| format!("Не удалось прочитать папку кэша: {e}"))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("Не удалось прочитать элемент кэша: {e}"))?;
        let item = entry.path();
        let metadata = std::fs::symlink_metadata(&item).map_err(|e| format!("Не удалось проверить элемент кэша: {e}"))?;
        if metadata.file_type().is_symlink() || metadata.is_file() {
            std::fs::remove_file(&item).map_err(|e| format!("Не удалось удалить файл кэша {}: {e}", item.display()))?;
        } else if metadata.is_dir() {
            std::fs::remove_dir_all(&item).map_err(|e| format!("Не удалось удалить каталог кэша {}: {e}", item.display()))?;
        }
    }
    Ok(())
}

#[tauri::command]
async fn get_data_root(_app: AppHandle) -> Result<String, String> {
    Ok(selected_data_root_override()?.map(|path| path.to_string_lossy().to_string()).unwrap_or_default())
}

#[tauri::command]
async fn set_data_root(selected_path: String) -> Result<String, String> {
    let selected = PathBuf::from(selected_path.trim().trim_matches('"'));
    let target = data_root_for_selected_path(&selected)?;
    let current = selected_data_root_override()?;
    if current.as_deref().is_some_and(|path| same_storage_path(path, &target)) {
        return Ok(target.to_string_lossy().to_string());
    }

    let target_for_create = target.clone();
    tokio::task::spawn_blocking(move || {
        std::fs::create_dir_all(&target_for_create).map_err(|error| format!(
            "Не удалось подготовить папку в выбранном расположении {}: {error}", target_for_create.display()
        ))?;
        let canonical = target_for_create.canonicalize().map_err(|error| format!("Не удалось проверить выбранную папку: {error}"))?;
        let probe = canonical.join(format!(".askozero-pending-root-test-{}", Uuid::new_v4().simple()));
        std::fs::write(&probe, b"ASKOZERO pending storage root")
            .map_err(|error| format!("Нет прав записи в выбранную папку {}: {error}", canonical.display()))?;
        std::fs::remove_file(&probe).map_err(|error| format!("Не удалось удалить временную проверку {}: {error}", probe.display()))?;
        // Do not copy the WebView2 profile while the current process still has
        // it open. The next bootstrap process runs only after this one exits.
        write_pending_data_root(&canonical)?;
        eprintln!("[Storage Root][PENDING_USER_SELECTION] {}", canonical.display());
        Ok::<(), String>(())
    }).await.map_err(|_| command_error(AppErrorCode::WriteFailed))??;
    Ok(target.to_string_lossy().to_string())
}

fn prepare_user_selected_storage_root(target: &Path, previous_root: Option<&Path>) -> Result<(), String> {
    #[cfg(windows)]
    {
        if !target.is_absolute() {
            return Err("Путь выбранного хранилища должен быть абсолютным локальным путём Windows. Автоматический путь не используется.".into());
        }
        let _ = windows_volume_root(target)?;
        let executable = std::env::current_exe()
            .map_err(|error| format!("Не удалось определить папку установленного ASKOZERO: {error}"))?;
        let install_dir = executable.parent()
            .ok_or_else(|| "Не удалось определить папку установленного ASKOZERO.".to_string())?;
        ensure_data_root_is_separate_from_installation(target, install_dir)?;
    }
    std::fs::create_dir_all(target).map_err(|e| format!(
        "Не удалось создать папку внутри выбранного пользователем расположения {}. Выберите другое место или проверьте права записи: {e}", target.display()
    ))?;
    let target = target.canonicalize().map_err(|e| format!("Не удалось проверить выбранную папку данных: {e}"))?;
    let probe = target.join(format!(".askozero-write-test-{}", Uuid::new_v4().simple()));
    std::fs::write(&probe, b"ASKOZERO explicit storage check")
        .map_err(|e| format!("Нет прав записи в выбранную папку {}: {e}", target.display()))?;
    std::fs::remove_file(&probe).map_err(|e| format!("Не удалось удалить тестовый файл {}: {e}", probe.display()))?;

    migrate_legacy_sources_into(&target, previous_root)?;
    // Persist the user's choice only after the target is writable and all
    // legacy sources have been copied or conflict-archived without deletion.
    write_data_root_override(&target)?;
    if let Err(error) = clear_pending_data_root() {
        // The committed DataRoot + consent marker are authoritative. A stale
        // pending value is harmless and can be cleared on the next launch.
        eprintln!("[Storage Root][PENDING_VALUE_CLEANUP_WARNING] {error}");
    }
    eprintln!("[Storage Root][USER_SELECTED] {}", target.display());
    Ok(())
}

fn show_storage_bootstrap_error_and_retry(app: AppHandle, message: String, previous_root: Option<PathBuf>) {
    use tauri_plugin_dialog::DialogExt;
    let retry_app = app.clone();
    app.dialog().message(message)
        .title("ASKOZERO — требуется выбрать хранилище")
        .kind(tauri_plugin_dialog::MessageDialogKind::Error)
        .show(move |_| request_user_storage_root(retry_app, previous_root));
}

fn request_pending_storage_migration(app: AppHandle, target: PathBuf, previous_root: Option<PathBuf>) {
    let worker_app = app.clone();
    // Keep the caller's original value for the thread-spawn failure path. The
    // background worker owns a separate clone for migration and retry UI.
    let previous_root_for_worker = previous_root.clone();
    let spawn_result = std::thread::Builder::new()
        .name("asko-pending-storage-migration".into())
        .spawn(move || {
            let result = prepare_user_selected_storage_root(&target, previous_root_for_worker.as_deref());
            if let Err(error) = result {
                let app = worker_app.clone();
                let previous_root_for_retry = previous_root_for_worker.clone();
                let _ = worker_app.run_on_main_thread(move || show_storage_bootstrap_error_and_retry(app, error, previous_root_for_retry));
                return;
            }
            let executable = match std::env::current_exe() {
                Ok(path) => path,
                Err(error) => {
                    let app = worker_app.clone();
                    let message = format!("Данные перенесены в {}, но не удалось перезапустить ASKOZERO: {error}. Запустите приложение ещё раз вручную.", target.display());
                    let _ = worker_app.run_on_main_thread(move || {
                        let exit_app = app.clone();
                        app.dialog().message(message).title("ASKOZERO").show(move |_| exit_app.exit(0));
                    });
                    return;
                }
            };
            match std::process::Command::new(&executable).current_dir(executable.parent().unwrap_or_else(|| Path::new("."))).spawn() {
                Ok(_) => worker_app.exit(0),
                Err(error) => {
                    let app = worker_app.clone();
                    let message = format!("Данные перенесены в {}, но автоматический перезапуск не удался: {error}. Запустите ASKOZERO вручную.", target.display());
                    let _ = worker_app.run_on_main_thread(move || {
                        let exit_app = app.clone();
                        app.dialog().message(message).title("ASKOZERO").show(move |_| exit_app.exit(0));
                    });
                }
            }
        });
    if let Err(error) = spawn_result {
        show_storage_bootstrap_error_and_retry(app, format!("Не удалось запустить перенос выбранного расположения: {error}"), previous_root);
    }
}

fn request_user_storage_root(app: AppHandle, previous_root: Option<PathBuf>) {
    use tauri_plugin_dialog::DialogExt;
    let callback_app = app.clone();
    app.dialog().file()
        .set_title("Выберите папку для данных ASKOZERO")
        .pick_folder(move |selected| {
            let Some(selected) = selected else {
                eprintln!("[Storage Root][BOOTSTRAP_CANCELLED] No location was selected; no data directory was created.");
                callback_app.exit(0);
                return;
            };
            let selected_path = match selected.into_path() {
                Ok(path) => path,
                Err(error) => {
                    show_storage_bootstrap_error_and_retry(callback_app, format!("Не удалось получить выбранный путь: {error}"), previous_root);
                    return;
                }
            };
            let worker_app = callback_app.clone();
            let previous_root_for_worker = previous_root.clone();
            let spawn_result = std::thread::Builder::new()
                .name("asko-storage-bootstrap".into())
                .spawn(move || {
                    let target = match data_root_for_selected_path(&selected_path) {
                        Ok(path) => path,
                        Err(error) => {
                            let app = worker_app.clone();
                            let _ = worker_app.run_on_main_thread(move || show_storage_bootstrap_error_and_retry(app, error, previous_root_for_worker.clone()));
                            return;
                        }
                    };
                    if let Err(error) = prepare_user_selected_storage_root(&target, previous_root_for_worker.as_deref()) {
                        let app = worker_app.clone();
                        let _ = worker_app.run_on_main_thread(move || show_storage_bootstrap_error_and_retry(app, error, Some(target)));
                        return;
                    }
                    let executable = match std::env::current_exe() {
                        Ok(path) => path,
                        Err(error) => {
                            let app = worker_app.clone();
                            let message = format!("Папка данных сохранена, но не удалось перезапустить ASKOZERO: {error}. Закройте это окно и запустите приложение снова.");
                            let _ = worker_app.run_on_main_thread(move || {
                                let exit_app = app.clone();
                                app.dialog().message(message).title("ASKOZERO").show(move |_| exit_app.exit(0));
                            });
                            return;
                        }
                    };
                    match std::process::Command::new(&executable).current_dir(executable.parent().unwrap_or_else(|| Path::new("."))).spawn() {
                        Ok(_) => worker_app.exit(0),
                        Err(error) => {
                            let app = worker_app.clone();
                            let message = format!("Папка данных сохранена: {}. Не удалось автоматически перезапустить ASKOZERO: {error}. Запустите приложение ещё раз вручную.", target.display());
                            let _ = worker_app.run_on_main_thread(move || {
                                let exit_app = app.clone();
                                app.dialog().message(message).title("ASKOZERO").show(move |_| exit_app.exit(0));
                            });
                        }
                    }
                });
            if let Err(error) = spawn_result {
                show_storage_bootstrap_error_and_retry(callback_app, format!("Не удалось запустить безопасную миграцию в фоне: {error}"), previous_root);
            }
        });
}

#[tauri::command]
async fn restart_application(app: AppHandle) -> Result<(), String> {
    let executable = std::env::current_exe().map_err(|error| format!("Не удалось определить EXE для перезапуска: {error}"))?;
    let working_dir = executable.parent().unwrap_or_else(|| Path::new(".")).to_path_buf();
    std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(450));
        if let Err(error) = std::process::Command::new(&executable).current_dir(working_dir).spawn() {
            eprintln!("[Storage Root][RESTART_FAILED] {error}");
            return;
        }
        app.exit(0);
    });
    Ok(())
}

#[tauri::command]
async fn get_storage_info(app: AppHandle, state: State<'_, AppState>) -> Result<StorageInfo, String> {
    let config = state.config.read().await.clone();
    let workspace = configured_workspace(&app, &config.workspace_dir)?;
    tokio::task::spawn_blocking(move || storage_info_for(&app, &workspace))
        .await.map_err(|_| command_error(AppErrorCode::ReadFailed))?
}

#[tauri::command]
async fn prepare_workspace_folders(app: AppHandle, state: State<'_, AppState>) -> Result<StorageInfo, String> {
    let config = state.config.read().await.clone();
    let workspace = configured_workspace(&app, &config.workspace_dir)?;
    tokio::task::spawn_blocking(move || {
        let folders = [
            workspace.join("Images"), workspace.join("Videos"), workspace.join("Audio"),
            workspace.join("Models"), workspace.join("Voice"), workspace.join("Training").join("Datasets"),
            workspace.join("Training").join("Checkpoints"), workspace.join("Exports"),
            workspace.join("Cache"),
        ];
        for folder in folders {
            std::fs::create_dir_all(&folder)
                .map_err(|e| format!("Не удалось создать каталог {}: {e}", folder.display()))?;
        }
        storage_info_for(&app, &workspace)
    }).await.map_err(|_| command_error(AppErrorCode::WriteFailed))?
}

#[tauri::command]
async fn clear_workspace_cache(app: AppHandle, state: State<'_, AppState>) -> Result<u64, String> {
    let config = state.config.read().await.clone();
    let workspace = configured_workspace(&app, &config.workspace_dir)?;
    tokio::task::spawn_blocking(move || {
        let cache = protector::validate_cache_directory(&workspace)?;
        let mut budget = StorageScanBudget::new(MAX_STORAGE_SCAN_ENTRIES, MAX_STORAGE_SCAN_DURATION);
        let size_before = storage_path_size(&cache, &mut budget)?;
        remove_cache_contents(&cache)?;
        Ok(size_before)
    }).await.map_err(|_| command_error(AppErrorCode::WriteFailed))?
}

#[tauri::command]
async fn detect_local_servers() -> Result<Vec<DetectedServer>, String> {
    // Probe only well-known localhost ports. No server is launched, no model is
    // downloaded, and no active profile is changed during discovery.
    let candidates = [
        ("ollama", "Ollama", "http://127.0.0.1:11434", "ollama_native"),
        ("lm_studio", "LM Studio", "http://127.0.0.1:1234", "openai_compatible"),
        ("llama_cpp", "llama.cpp · 8080", "http://127.0.0.1:8080", "openai_compatible"),
        ("llama_cpp", "llama.cpp · 9931", "http://127.0.0.1:9931", "openai_compatible"),
        ("vllm", "vLLM", "http://127.0.0.1:8000", "openai_compatible"),
    ];
    let mut found = Vec::new();
    for (provider, name, base_url, protocol) in candidates {
        let mut profile = ModelProfile {
            id: format!("detected-{}", Uuid::new_v4().simple()),
            name: name.into(), provider_id: provider.into(), api_protocol: protocol.into(),
            base_url: base_url.into(), model: String::new(), enabled: true,
            ..ModelProfile::default()
        };
        if let Ok(models) = model_hub::discover_models(&profile).await {
            let rating = if models.is_empty() { "normal" } else { "good" };
            if let Some(first) = models.first() { profile.model = first.id.clone(); }
            let message = format!("Доступно моделей: {} · {}", models.len(), rating);
            found.push(DetectedServer { profile, models, rating: rating.into(), message });
        }
    }
    Ok(found)
}

#[tauri::command]
async fn check_video_server(app: AppHandle, state: State<'_, AppState>) -> Result<VideoServerCheck, String> {
    let config = state.config.read().await.clone();
    let settings = config.video;
    if let Err(error) = validate_remote_http("workflow server", &settings.base_url, settings.allow_insecure_http) {
        return Ok(VideoServerCheck { status: "unavailable".into(), details: error, reachable: false, workflows_ready: 0, workflows_total: 3 });
    }
    let workflows = [settings.workflow_generate_path, settings.workflow_edit_path, settings.workflow_reference_path];
    let workspace = tasks::resolve_workspace(&app, &config.workspace_dir).ok();
    let mut workflow_nodes = std::collections::HashSet::<String>::new();
    let mut workflow_problems = Vec::<String>::new();
    let mut workflows_ready = 0usize;

    for (index, raw) in workflows.iter().enumerate() {
        if raw.trim().is_empty() {
            workflow_problems.push(format!("workflow #{} не выбран", index + 1));
            continue;
        }
        let raw_path = PathBuf::from(raw.trim());
        let path = if raw_path.is_absolute() {
            raw_path
        } else if let Some(root) = workspace.as_ref() {
            root.join(raw_path)
        } else {
            workflow_problems.push(format!("не удалось разрешить путь workflow #{}", index + 1));
            continue;
        };
        let bytes = match read_file_capped(&path, 16 * 1024 * 1024, "workflow JSON").await {
            Ok(value) => value,
            Err(error) => {
                workflow_problems.push(format!("workflow #{} недоступен или превышает лимит 16 МиБ: {} ({error})", index + 1, path.display()));
                continue;
            }
        };
        let value: Value = match serde_json::from_slice(&bytes) {
            Ok(value) => value,
            Err(error) => {
                workflow_problems.push(format!("workflow #{} содержит некорректный JSON: {error}", index + 1));
                continue;
            }
        };
        let Some(nodes) = value.as_object() else {
            workflow_problems.push(format!("workflow #{} должен быть workflow server API JSON object", index + 1));
            continue;
        };
        let mut found_node = false;
        for node in nodes.values() {
            if let Some(class_type) = node.get("class_type").and_then(Value::as_str) {
                workflow_nodes.insert(class_type.to_string());
                found_node = true;
            }
        }
        if !found_node {
            workflow_problems.push(format!("workflow #{} не содержит class_type; проверьте экспорт API Format", index + 1));
            continue;
        }
        workflows_ready += 1;
    }

    let base = match model_hub::normalize_base_url(&settings.base_url) {
        Ok(value) => value,
        Err(error) => return Ok(VideoServerCheck { status: "unavailable".into(), details: error, reachable: false, workflows_ready, workflows_total: 3 }),
    };
    let client = match reqwest::Client::builder().connect_timeout(Duration::from_secs(3)).timeout(Duration::from_secs(10)).build() {
        Ok(value) => value,
        Err(error) => return Ok(VideoServerCheck { status: "unavailable".into(), details: error.to_string(), reachable: false, workflows_ready, workflows_total: 3 }),
    };
    let mut request = client.get(format!("{}/system_stats", base));
    if !settings.api_key_env.trim().is_empty() {
        match std::env::var(settings.api_key_env.trim()) {
            Ok(secret) if !secret.trim().is_empty() => request = request.bearer_auth(secret.trim()),
            _ => return Ok(VideoServerCheck { status: "unavailable".into(), details: format!("Не задана переменная API-ключа {}", settings.api_key_env), reachable: false, workflows_ready, workflows_total: 3 }),
        }
    }
    match request.send().await {
        Ok(response) if response.status().is_success() => {
            let mut object_info_request = client.get(format!("{}/object_info", base));
            if !settings.api_key_env.trim().is_empty() {
                if let Ok(secret) = std::env::var(settings.api_key_env.trim()) {
                    object_info_request = object_info_request.bearer_auth(secret.trim());
                }
            }
            let object_info = match object_info_request.send().await {
                Ok(response) if response.status().is_success() => {
                    match model_hub::read_bounded_response_body(response, 32 * 1024 * 1024).await {
                        Ok(bytes) => serde_json::from_slice::<Value>(&bytes).ok(),
                        Err(_) => None,
                    }
                }
                _ => None,
            };
            let Some(registry) = object_info.and_then(|value| value.as_object().cloned()) else {
                let details = format!("workflow server отвечает, но /object_info недоступен: совместимость типов узлов не подтверждена. Проверено workflow: {workflows_ready}/3. {}",
                    workflow_problems.join("; "));
                return Ok(VideoServerCheck { status: "partial".into(), details, reachable: true, workflows_ready, workflows_total: 3 });
            };
            let missing_nodes: Vec<String> = workflow_nodes.iter().filter(|class_type| !registry.contains_key(*class_type)).cloned().collect();
            let ready = workflows_ready == 3 && workflow_problems.is_empty() && missing_nodes.is_empty();
            let mut details = if ready {
                format!("Сервер отвечает; все три workflow найдены, JSON проверен, типы узлов доступны ({}).", workflow_nodes.len())
            } else {
                format!("Сервер отвечает; валидных workflow: {workflows_ready}/3.")
            };
            if !workflow_problems.is_empty() { details.push_str(&format!(" Проблемы: {}.", workflow_problems.join("; "))); }
            if !missing_nodes.is_empty() { details.push_str(&format!(" Отсутствующие custom nodes: {}.", missing_nodes.join(", "))); }
            Ok(VideoServerCheck { status: if ready { "ready" } else { "partial" }.into(), details, reachable: true, workflows_ready, workflows_total: 3 })
        }
        Ok(response) => Ok(VideoServerCheck { status: "unavailable".into(), details: format!("workflow server вернул HTTP {} на /system_stats", response.status()), reachable: false, workflows_ready, workflows_total: 3 }),
        Err(error) => Ok(VideoServerCheck { status: "unavailable".into(), details: format!("workflow server недоступен: {error}"), reachable: false, workflows_ready, workflows_total: 3 }),
    }
}

async fn record_model_endpoint_probe(state: &AppState, result: &Result<Vec<ModelInfo>, String>) {
    let (level, status, message) = match result {
        Ok(models) if models.is_empty() => ("info", "catalog_empty", "Endpoint ответил, но не сообщил ни одной доступной модели.".to_string()),
        Ok(models) => ("info", "catalog_available", format!("Endpoint ответил; сервер сообщил моделей: {}.", models.len())),
        Err(_) => ("warning", "catalog_probe_failed", "Endpoint или каталог моделей не прошёл проверку. Подробности доступны в карточке подключения.".to_string()),
    };
    let id = Uuid::new_v4().simple().to_string();
    let timestamp = chrono::Utc::now().to_rfc3339();
    qa_core::record_runtime_event(&state.qa_events, "model_endpoint", level, status, &message, &timestamp, &id).await;
}

#[tauri::command]
async fn discover_models(state: State<'_, AppState>, profile_id: String) -> Result<Vec<ModelInfo>, String> {
    let result = protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = model_hub::find_profile(&config.profiles, &profile_id)?.clone();
        // Model discovery is deliberately probe-only. Adding a connection or
        // refreshing its catalogue must never spawn a managed llama-server as a
        // side effect. Managed local servers start only on an explicit runtime
        // action (chat/generation), where the user expects model execution.
        model_hub::discover_models(&profile).await
    }).await;
    record_model_endpoint_probe(&state, &result).await;
    result
}

/// Explicit per-profile user action: start the configured managed llama.cpp
/// server when this is a local profile, then query its real OpenAI-compatible
/// model catalogue. The passive discovery commands above remain probe-only.
#[tauri::command]
async fn start_profile_and_discover_models(
    app: AppHandle,
    state: State<'_, AppState>,
    profile_id: String,
) -> Result<Vec<ModelInfo>, String> {
    let result = protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = model_hub::find_profile(&config.profiles, &profile_id)?.clone();
        let is_local_llama = profile.provider_id.eq_ignore_ascii_case("llama_cpp")
            && url::Url::parse(&profile.base_url).ok().and_then(|url| url.host_str().map(|host| {
                host.eq_ignore_ascii_case("localhost") || host == "127.0.0.1" || host == "::1"
            })).unwrap_or(false);
        if is_local_llama && !profile.server_path.trim().is_empty() && !profile.model_path.trim().is_empty() {
            tasks::ensure_profile_server(&app, &state, &profile).await?;
        }
        model_hub::discover_models_with_timeout(
            &profile,
            Duration::from_secs(3),
            Duration::from_secs(8),
        ).await
    }).await;
    record_model_endpoint_probe(&state, &result).await;
    if let Err(error) = &result {
        tasks::record_event(
            &app, &state, "model_endpoint", "error", "managed_local_refresh_failed",
            qa_core::sanitize_diagnostic_message(error),
        ).await;
    }
    result
}

#[tauri::command]
async fn discover_all_models(state: State<'_, AppState>) -> Result<Vec<(String, Result<Vec<ModelInfo>, String>)>, String> {
    protect_native_command(async {
        let config = state.config.read().await.clone();
        let mut results = Vec::new();
        for profile in config.profiles.into_iter().filter(|p| p.enabled) {
            let id = profile.id.clone();
            let result = model_hub::discover_models(&profile).await;
            record_model_endpoint_probe(&state, &result).await;
            results.push((id, result));
        }
        Ok(results)
    }).await
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct LocalModelFile {
    path: String,
    name: String,
    format: String,
    size_bytes: u64,
    modified_at_unix: Option<u64>,
    requires_engine: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct AiAsset {
    path: String,
    name: String,
    kind: String,
    format: String,
    status: String,
    details: String,
    details_key: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    source_url: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct AiDiscoveryWarning {
    code: String,
    path: String,
    error: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct AiDiscoveryResult {
    root: String,
    scanned_directories: usize,
    assets: Vec<AiAsset>,
    warnings: Vec<String>,
    #[serde(default)]
    warning_details: Vec<AiDiscoveryWarning>,
    reached_limit: bool,
}

fn huggingface_cached_repo_url(path: &Path) -> Option<String> {
    for component in path.components() {
        let component = component.as_os_str().to_string_lossy();
        let Some(repository) = component.strip_prefix("models--") else { continue; };
        let (owner, model) = repository.split_once("--")?;
        let is_safe = |value: &str| !value.is_empty() && value.chars().all(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '-' | '_' | '.'));
        if is_safe(owner) && is_safe(model) {
            return Some(format!("https://huggingface.co/{owner}/{model}"));
        }
    }
    None
}

fn discovery_source_url(kind: &str, name: &str, path: &Path) -> String {
    let encoded = url::form_urlencoded::byte_serialize(name.trim().as_bytes()).collect::<String>();
    let lower = name.to_ascii_lowercase();
    match kind {
        "model" | "model_component" => huggingface_cached_repo_url(path).unwrap_or_else(|| format!("https://huggingface.co/models?search={encoded}")),
        "llm_server" if lower.contains("ollama") => "https://github.com/ollama/ollama".into(),
        "llm_server" if lower.contains("llama") => "https://github.com/ggml-org/llama.cpp".into(),
        "llm_server" => format!("https://github.com/search?q={encoded}&type=repositories"),
        "image_engine" if lower.contains("stable-diffusion") || lower.contains("sd-cli") => "https://github.com/leejet/stable-diffusion.cpp".into(),
        "image_engine" => format!("https://github.com/search?q={encoded}&type=repositories"),
        "python_runtime" => "https://www.python.org/downloads/windows/".into(),
        "video_engine" => "https://github.com/Comfy-Org/ComfyUI".into(),
        "workflow" => format!("https://github.com/search?q={encoded}%20workflow server%20workflow&type=code"),
        "media_tool" if lower.contains("ffmpeg") => "https://ffmpeg.org/download.html".into(),
        "media_tool" => format!("https://github.com/search?q={encoded}&type=repositories"),
        _ => format!("https://github.com/search?q={encoded}&type=repositories"),
    }
}

fn classify_ai_asset(path: &Path) -> Option<AiAsset> {
    let file_name = path.file_name()?.to_string_lossy().to_string();
    let lower_name = file_name.to_lowercase();
    let ext = path.extension().and_then(|e| e.to_str()).unwrap_or_default().to_lowercase();
    let full_lower = path.to_string_lossy().to_lowercase();

    let (kind, format, details_key, details) = match ext.as_str() {
        "gguf" | "ggml" => {
            let auxiliary = ["clip", "t5", "vae", "ae.", "autoencoder", "text_encoder", "encoder", "vision"].iter().any(|key| lower_name.contains(key));
            if auxiliary {
                ("model_component", ext.clone(), "model_component", "Вспомогательный компонент модели. Требуется подобрать совместимый основной движок.".to_string())
            } else {
                ("model", ext.clone(), "model_weights", "Файл весов распознан. Архитектуру и поддержку конкретной версией движка нужно проверить отдельно.".to_string())
            }
        }
        "safetensors" | "ckpt" | "pt" | "pth" | "bin" => {
            let auxiliary = ["clip", "t5", "vae", "ae.", "autoencoder", "text_encoder", "encoder", "vision"].iter().any(|key| lower_name.contains(key));
            if auxiliary {
                ("model_component", ext.clone(), "model_component", "Похоже на вспомогательный компонент модели; нужен совместимый скрипт загрузки компонентов.".to_string())
            } else {
                ("model", ext.clone(), "model_weights", "Файл весов распознан. Формат сам по себе не подтверждает совместимость с выбранным движком.".to_string())
            }
        }
        "exe" if lower_name == "llama-server.exe" || lower_name == "llama-server" =>
            ("llm_server", "exe".to_string(), "llama_server", "Исполняемый сервер llama.cpp. Проверка версии и загрузки модели ещё не выполнялась.".to_string()),
        "exe" if lower_name == "ollama.exe" =>
            ("llm_server", "exe".to_string(), "ollama_server", "Исполняемый файл Ollama. Проверка установки и локального API ещё не выполнялась.".to_string()),
        "exe" if lower_name == "sd-cli.exe" || lower_name.contains("stable-diffusion") =>
            ("image_engine", "exe".to_string(), "image_engine", "Исполняемый файл движка изображений. Совместимость с найденными весами нужно проверить.".to_string()),
        "exe" if lower_name == "ffmpeg.exe" =>
            ("media_tool", "exe".to_string(), "ffmpeg", "FFmpeg обнаружен. Наличие и версия нужных видеокодеков не проверялись.".to_string()),
        "exe" if lower_name == "python.exe" || lower_name == "pythonw.exe" =>
            ("python_runtime", "exe".to_string(), "python_runtime", "Интерпретатор Python. Версия и необходимые ML-пакеты не проверялись.".to_string()),
        "py" if lower_name == "main.py" && full_lower.contains("comfyui") =>
            ("video_engine", "py".to_string(), "comfyui", "Обнаружен главный файл workflow server. Наличие узлов и моделей для конкретного workflow не проверено.".to_string()),
        "json" if path_contains_workflow(&full_lower) =>
            ("workflow", "json".to_string(), "workflow", "Возможный workflow. Его структура и наличие требуемых узлов ещё не проверены.".to_string()),
        _ => return None,
    };

    let name = path.file_stem().and_then(|n| n.to_str()).unwrap_or(&file_name).to_string();
    let source_url = discovery_source_url(kind, &name, path);
    Some(AiAsset {
        path: path.to_string_lossy().to_string(),
        name,
        kind: kind.to_string(),
        format,
        status: "normal".to_string(),
        details,
        details_key: details_key.to_string(),
        source_url: Some(source_url),
    })
}

fn path_contains_workflow(value: &str) -> bool {
    value.contains("workflow") || value.contains("workflows")
}

fn apply_preliminary_compatibility(assets: &mut [AiAsset]) {
    let has_llama_server = assets.iter().any(|asset| asset.kind == "llm_server" && asset.name.to_lowercase().contains("llama-server"));
    let has_gguf = assets.iter().any(|asset| asset.kind == "model" && asset.format == "gguf");
    if has_llama_server && has_gguf {
        for asset in assets.iter_mut().filter(|asset| asset.kind == "llm_server" || (asset.kind == "model" && asset.format == "gguf")) {
            asset.status = "normal".into();
            asset.details = format!("Предварительная связка llama.cpp + GGUF распознана. Поддержку архитектуры, версию движка и реальную загрузку модели нужно проверить запуском.");
            asset.details_key = "preliminary_llama_gguf".into();
        }
    }
    if has_llama_server {
        // A disk scan discovers independent files, not a user-selected pairing.
        // Never mark an unrelated Safetensors file as incompatible merely because
        // llama-server.exe exists somewhere else on the same drive.
        for asset in assets.iter_mut().filter(|asset| asset.kind == "model" && asset.format == "safetensors") {
            asset.status = "normal".into();
            asset.details = "Safetensors распознан как отдельный файл весов. Он не загружается напрямую через llama.cpp; для этой модели потребуется другой совместимый движок либо отдельный GGUF-файл. Совместимость именно этой сборки ещё не проверена.".into();
            asset.details_key = "safetensors_with_llama".into();
        }
        if !has_gguf {
            for asset in assets.iter_mut().filter(|asset| asset.kind == "llm_server") {
                asset.status = "normal".into();
                asset.details = "Сервер llama.cpp обнаружен, но подходящая модель в выбранных результатах не найдена. Это не ошибка сервера: выберите модель отдельно, после чего можно проверить конкретную связку.".into();
                asset.details_key = "llama_server_without_model".into();
            }
        }
    }
}

fn inspect_paths(paths: Vec<String>) -> Vec<AiAsset> {
    let mut assets = Vec::new();
    let mut seen = std::collections::HashSet::new();
    for value in paths {
        let path = PathBuf::from(value);
        if !path.is_file() { continue; }
        let key = path.to_string_lossy().to_lowercase();
        if !seen.insert(key) { continue; }
        if let Some(asset) = classify_ai_asset(&path) { assets.push(asset); }
    }
    assets.sort_by(|a, b| a.kind.cmp(&b.kind).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())));
    assets
}

#[tauri::command]
async fn inspect_ai_paths(paths: Vec<String>) -> Result<Vec<AiAsset>, String> {
    if paths.is_empty() { return Ok(Vec::new()); }
    tokio::task::spawn_blocking(move || {
        let mut assets = inspect_paths(paths);
        apply_preliminary_compatibility(&mut assets);
        assets
    }).await.map_err(|e| format!("Не удалось проверить выбранные пути: {e}"))
}

#[tauri::command]
async fn list_scan_roots() -> Result<Vec<String>, String> {
    tokio::task::spawn_blocking(|| {
        #[cfg(windows)]
        {
            (b'A'..=b'Z')
                .map(|letter| format!("{}:\\", letter as char))
                .filter(|root| Path::new(root).is_dir())
                .collect::<Vec<_>>()
        }
        #[cfg(not(windows))]
        {
            vec!["/".to_string()]
        }
    }).await.map_err(|e| format!("Не удалось получить список дисков: {e}"))
}

#[tauri::command]
async fn scan_ai_assets(root_path: String) -> Result<AiDiscoveryResult, String> {
    let root = PathBuf::from(root_path.trim());
    if root.as_os_str().is_empty() { return Err("Сначала выберите диск или корневую папку для поиска".into()); }
    if !root.exists() || !root.is_dir() { return Err(format!("Выбранный путь не является доступной папкой: {}", root.display())); }

    tokio::task::spawn_blocking(move || {
        const MAX_ASSETS: usize = 2500;
        const MAX_DIRECTORIES: usize = 300_000;
        const SKIP_DIRS: &[&str] = &["$recycle.bin", "system volume information", "windows", "windowsapps", "node_modules", ".git", "__pycache__", ".venv", "venv", "target", "proc", "sys", "dev"];
        let root_display = root.to_string_lossy().to_string();
        let mut stack = vec![root.clone()];
        let mut visited = std::collections::HashSet::new();
        let mut assets = Vec::new();
        let mut warnings = Vec::new();
        let mut warning_details = Vec::new();
        let mut scanned_directories = 0usize;
        let mut reached_limit = false;

        while let Some(folder) = stack.pop() {
            let key = folder.to_string_lossy().to_lowercase();
            if !visited.insert(key) { continue; }
            scanned_directories += 1;
            if scanned_directories > MAX_DIRECTORIES { reached_limit = true; break; }

            let entries = match std::fs::read_dir(&folder) {
                Ok(entries) => entries,
                Err(error) => {
                    if warnings.len() < 12 {
                        let path = folder.to_string_lossy().to_string();
                        let detail = error.to_string();
                        warnings.push(format!("Пропущена недоступная папка {path}: {detail}"));
                        warning_details.push(AiDiscoveryWarning { code: "directory_unavailable".into(), path, error: detail });
                    }
                    continue;
                }
            };

            for entry in entries.flatten() {
                let path = entry.path();
                let file_type = match entry.file_type() { Ok(value) => value, Err(_) => continue };
                // Do not follow symlinks/junctions: scanning stays inside the selected root.
                if file_type.is_symlink() { continue; }
                if file_type.is_dir() {
                    let name = path.file_name().and_then(|n| n.to_str()).unwrap_or_default().to_lowercase();
                    if SKIP_DIRS.contains(&name.as_str()) { continue; }
                    stack.push(path);
                    continue;
                }
                if file_type.is_file() {
                    if let Some(asset) = classify_ai_asset(&path) {
                        assets.push(asset);
                        if assets.len() >= MAX_ASSETS { reached_limit = true; break; }
                    }
                }
            }
            if reached_limit { break; }
        }

        apply_preliminary_compatibility(&mut assets);
        assets.sort_by(|a, b| a.kind.cmp(&b.kind).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())));
        AiDiscoveryResult { root: root_display, scanned_directories, assets, warnings, warning_details, reached_limit }
    }).await.map_err(|e| format!("Ошибка сканирования выбранного диска: {e}"))
}

fn validate_local_model_scan_paths(paths: &[String]) -> Result<(), &'static str> {
    const MAX_ROOTS: usize = 64;
    const MAX_PATH_BYTES: usize = 32 * 1024;
    // Bound the input vector itself, including blank entries, before walking it.
    if paths.len() > MAX_ROOTS {
        return Err("too many scan roots");
    }
    let mut root_count = 0usize;
    for path in paths.iter().filter(|path| !path.trim().is_empty()) {
        root_count += 1;
        if path.len() > MAX_PATH_BYTES {
            return Err("scan path is too long");
        }
    }
    if root_count == 0 {
        return Err("at least one scan folder is required");
    }
    Ok(())
}

fn validate_local_model_scan_budget(
    scanned_entries: usize,
    scanned_directories: usize,
    model_files: usize,
) -> Result<(), &'static str> {
    const MAX_SCANNED_ENTRIES: usize = 30_000;
    const MAX_SCANNED_DIRECTORIES: usize = 2_000;
    const MAX_MODEL_FILES: usize = 1_000;
    if scanned_entries > MAX_SCANNED_ENTRIES {
        return Err("model scan entry limit exceeded");
    }
    if scanned_directories > MAX_SCANNED_DIRECTORIES {
        return Err("model scan directory limit exceeded");
    }
    if model_files > MAX_MODEL_FILES {
        return Err("model scan result limit exceeded");
    }
    Ok(())
}

fn local_model_scan_path_identity(path: &Path) -> String {
    let value = path.to_string_lossy().to_string();
    if cfg!(windows) { value.to_lowercase() } else { value }
}

#[tauri::command]
async fn search_model_catalog(
    app: AppHandle,
    query: String,
    limit: Option<usize>,
) -> Result<Vec<Value>, String> {
    // Catalog lookup is user-initiated only. An empty query returns no results
    // and does not trigger a provider/model preference or background discovery.
    if query.trim().is_empty() {
        return Ok(Vec::new());
    }
    let bounded_limit = limit.unwrap_or(20).clamp(1, 100);
    let catalog_dir = app_data_dir(&app)?.join("catalog");
    let cache_file = catalog_dir.join("model-catalog.json");
    if !cache_file.is_file() {
        // Preserve the lightweight catalog cache from older versions without
        // keeping a provider-specific filename in new data layouts.
        let legacy_cache = catalog_dir.join("huggingface-models.json");
        if legacy_cache.is_file() {
            let _ = std::fs::copy(&legacy_cache, &cache_file);
        }
    }
    model_hub::search_public_model_catalog(&query, bounded_limit, &cache_file).await
}

#[tauri::command]
async fn scan_local_models(paths: Vec<String>) -> Result<Vec<LocalModelFile>, String> {
    if validate_local_model_scan_paths(&paths).is_err() {
        return Err(command_error(AppErrorCode::InvalidInput));
    }
    let results = tokio::task::spawn_blocking(move || -> Result<Vec<LocalModelFile>, &'static str> {
        use std::time::UNIX_EPOCH;
        const MAX_DEPTH: usize = 4;
        const MAX_ROOTS: usize = 64;
        const MAX_SCAN_DURATION: std::time::Duration = std::time::Duration::from_secs(45);
        let scan_deadline = std::time::Instant::now() + MAX_SCAN_DURATION;
        let mut found = Vec::new();
        let mut visited = std::collections::HashSet::new();
        let mut stack: Vec<(PathBuf, usize)> = paths.into_iter()
            .filter(|p| !p.trim().is_empty())
            .take(MAX_ROOTS)
            .map(|p| (PathBuf::from(p), 0)).collect();
        let allowed = ["gguf", "safetensors", "ckpt", "bin", "pt", "pth", "onnx"];
        let mut scanned_directories = 0usize;
        let mut scanned_entries = 0usize;
        while let Some((folder, depth)) = stack.pop() {
            if std::time::Instant::now() >= scan_deadline { return Err("model scan time limit exceeded"); }
            if depth > MAX_DEPTH { return Err("model scan depth limit exceeded"); }
            // Inspect the caller-supplied path before canonicalization: canonicalize()
            // follows a symlink, so checking only the canonical path would be too late.
            let original_metadata = match std::fs::symlink_metadata(&folder) {
                Ok(metadata) => metadata,
                Err(_) if depth == 0 => return Err("model scan root is unavailable"),
                Err(_) => continue, // A child may have disappeared while the scan was running.
            };
            if !original_metadata.is_dir() || original_metadata.file_type().is_symlink() {
                if depth == 0 { return Err("model scan root is not a real directory"); }
                continue;
            }
            // Canonical identities avoid duplicate rows when overlapping roots are
            // configured, and child symlink entries are rejected below.
            let canonical_folder = match folder.canonicalize() {
                Ok(path) => path,
                Err(_) if depth == 0 => return Err("model scan root cannot be resolved"),
                Err(_) => continue,
            };
            let key = local_model_scan_path_identity(&canonical_folder);
            if !visited.insert(key) { continue; }
            let folder_metadata = match std::fs::metadata(&canonical_folder) {
                Ok(metadata) => metadata,
                Err(_) if depth == 0 => return Err("model scan root cannot be inspected"),
                Err(_) => continue,
            };
            if !folder_metadata.is_dir() {
                if depth == 0 { return Err("model scan root is not a directory"); }
                continue;
            }
            let entries = std::fs::read_dir(&canonical_folder)
                .map_err(|_| "model scan directory cannot be enumerated")?;
            scanned_directories = scanned_directories.saturating_add(1);
            validate_local_model_scan_budget(scanned_entries, scanned_directories, found.len())?;
            for entry in entries {
                if std::time::Instant::now() >= scan_deadline { return Err("model scan time limit exceeded"); }
                scanned_entries = scanned_entries.saturating_add(1);
                validate_local_model_scan_budget(scanned_entries, scanned_directories, found.len())?;
                let entry = entry.map_err(|_| "model scan directory entry cannot be read")?;
                let path = entry.path();
                let file_type = entry.file_type().map_err(|_| "model scan entry type cannot be read")?;
                if file_type.is_symlink() { continue; }
                if file_type.is_dir() {
                    if depth < MAX_DEPTH {
                        stack.push((path, depth + 1));
                    } else {
                        // Never present a depth-truncated inventory as complete.
                        return Err("model scan depth limit exceeded");
                    }
                    continue;
                }
                if !file_type.is_file() { continue; }
                let ext = path.extension().and_then(|e| e.to_str()).unwrap_or_default().to_lowercase();
                if !allowed.contains(&ext.as_str()) { continue; }
                validate_local_model_scan_budget(scanned_entries, scanned_directories, found.len().saturating_add(1))?;
                let metadata = entry.metadata().map_err(|_| "model scan model metadata cannot be read")?;
                let name = path.file_stem().and_then(|n| n.to_str()).unwrap_or("model").to_string();
                let modified_at_unix = metadata.modified().ok()
                    .and_then(|time| time.duration_since(UNIX_EPOCH).ok())
                    .map(|duration| duration.as_secs());
                found.push(LocalModelFile {
                    path: path.to_string_lossy().to_string(), name, format: ext,
                    size_bytes: metadata.len(), modified_at_unix, requires_engine: true,
                });
            }
        }
        found.sort_by(|a, b| b.size_bytes.cmp(&a.size_bytes).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())));
        Ok(found)
    }).await.map_err(|e| e.to_string())?
        .map_err(|error| {
            if error.contains("limit exceeded") {
                command_error(AppErrorCode::ScanLimitExceeded)
            } else if error.contains("root is unavailable") || error.contains("root cannot be resolved") {
                command_error(AppErrorCode::NotFound)
            } else {
                command_error(AppErrorCode::ReadFailed)
            }
        })?;
    Ok(results)
}

#[tauri::command]
async fn summarize_chat(app: AppHandle, state: State<'_, AppState>, profile_id: String, previous_summary: String, messages: Vec<chat::ChatMessage>) -> Result<String, String> {
    protect_native_command(async {
        let config = state.config.read().await.clone();
        let profile = model_hub::find_profile(&config.profiles, &profile_id)?.clone();
        // Automatic summaries use the same local GPU coordinator as normal chat.
        let needs_local_gpu = tasks::profile_uses_local_gpu(&profile);
        let _gpu_guard = if needs_local_gpu {
            Some(state.gpu_runtime_gate.clone().lock_owned().await)
        } else { None };
        if needs_local_gpu {
            tasks::suspend_managed_audio_server_for_gpu_task(&app, &state).await?;
        }
        tasks::ensure_profile_server(&app, &state, &profile).await?;
        chat::summarize_conversation(&config, &profile_id, &previous_summary, &messages).await
    }).await
}

// Tauri generates an async dispatch adapter for every command. These four
// workflows create unusually large async state machines (process output, request
// bodies, cancellation and nested HTTP streams). Box the inner state machine so
// the generated IPC adapter carries a small pointer rather than a multi-megabyte
// future value on the command-dispatch path.
#[tauri::command]
async fn chat_stream(app: AppHandle, state: State<'_, AppState>, request: ChatRequest) -> Result<bool, String> {
    Box::pin(async move {
        if request.request_id.trim().is_empty() { return Err("Пустой идентификатор запроса".into()); }
        let config = state.config.read().await.clone();
        let selected = model_hub::find_profile(&config.profiles, &request.profile_id)?.clone();
        let request_id = request.request_id.clone();
        let mut cancel_rx = register_request_cancellation(&state, &request_id).await?;

        // The entire operation, including waiting for the shared GPU permit,
        // managed-server preparation, streaming and bounded OOM recovery, stays
        // inside the panic boundary. Cancellation while queued is a normal result
        // and still flows through the single cleanup path below.
        let result = protect_native_command(async {
            // Serialize only local GPU-bound chat with Media Studio generation.
            // Remote chat and CPU-only local profiles remain fully concurrent.
            let _gpu_guard = if tasks::profile_uses_local_gpu(&selected) {
                Some(tokio::select! {
                    _ = &mut cancel_rx => return Ok(false),
                    guard = state.gpu_runtime_gate.clone().lock_owned() => guard,
                })
            } else { None };

            let operation_result = async {
                if tasks::profile_uses_local_gpu(&selected) {
                    tasks::suspend_managed_audio_server_for_gpu_task(&app, &state).await?;
                }
                tasks::ensure_profile_server(&app, &state, &selected).await?;
                chat::stream_chat(app.clone(), config, request, cancel_rx).await
            }.await;

            // OOM auto-unload is intentionally limited to inference requests and
            // only to a llama-server child owned by ASKOZERO. Training and external
            // endpoints are never stopped by this recovery path.
            if let Err(message) = &operation_result {
                if AppErrorCode::classify_message(message) == AppErrorCode::ResourceExhausted {
                    if let Err(unload_error) = tasks::unload_managed_profile_server_after_oom(&app, &state, &selected).await {
                        eprintln!("[Inference OOM recovery] {unload_error}");
                    }
                }
            }
            operation_result
        }).await;
        unregister_request_cancellation(&state, &request_id).await;

        let (level, status, message) = match &result {
            Ok(true) => ("info", "generation_verified", "Реальный ответ от выбранной модели получен и передан в чат."),
            Ok(false) => ("info", "cancelled", "Запрос генерации отменён до подтверждения завершённого ответа."),
            Err(_) => ("warning", "generation_failed", "Проверка генерации не пройдена. Подробности переданы в интерфейс чата."),
        };
        let event_id = Uuid::new_v4().simple().to_string();
        let timestamp = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default().as_secs().to_string();
        qa_core::record_runtime_event(&state.qa_events, "model_generation", level, status, message, &timestamp, &event_id).await;
        result
    }).await
}

#[tauri::command]
async fn stop_chat(state: State<'_, AppState>, request_id: String) -> Result<bool, String> {
    let sender = state.chat_cancel_tokens.lock().await.remove(request_id.trim());
    if let Some(sender) = sender {
        let _ = sender.send(());
        Ok(true)
    } else {
        Ok(false)
    }
}

#[tauri::command]
async fn deep_synthesis(app: AppHandle, state: State<'_, AppState>, request: SynthesisRequest) -> Result<SynthesisResponse, String> {
    Box::pin(async move {
        if request.request_id.trim().is_empty() { return Err("Пустой идентификатор синтеза".into()); }
        let config = state.config.read().await.clone();
        let request_id = request.request_id.clone();
        let mut cancel_rx = register_request_cancellation(&state, &request_id).await?;
        // Deep synthesis may call several local profiles and its final model. Hold
        // one shared GPU permit for the whole operation so it cannot collide with
        // Media Studio. Remote-only synthesis remains concurrent.
        let needs_local_gpu = request.profile_ids.iter()
            .chain(std::iter::once(&request.final_profile_id))
            .chain(std::iter::once(&config.active_profile_id))
            .filter_map(|id| model_hub::find_profile(&config.profiles, id).ok())
            .any(tasks::profile_uses_local_gpu);
        // Keep cancellation while queued and the synthesis operation inside the
        // same unwind boundary; all exits then share the cleanup below.
        let result = protect_native_command(async {
            let _gpu_guard = if needs_local_gpu {
                Some(tokio::select! {
                    _ = &mut cancel_rx => return Err("Запрос отменён".into()),
                    guard = state.gpu_runtime_gate.clone().lock_owned() => guard,
                })
            } else { None };
            if needs_local_gpu {
                tasks::suspend_managed_audio_server_for_gpu_task(&app, &state).await?;
            }
            chat::deep_synthesis(app.clone(), &state, config, request, cancel_rx).await
        }).await;
        unregister_request_cancellation(&state, &request_id).await;
        if result.is_err() {
            tasks::record_event(
                &app, &state, "runtime", "error", "deep_synthesis_failed",
                "Глубокий синтез не завершился. Подробности доступны в журнале диагностики.".to_string(),
            ).await;
        }
        result
    }).await
}

async fn execute_lora_adapter_operation(
    app: &AppHandle,
    state: &AppState,
    operation: &str,
    adapter_path: String,
    base_model: Option<String>,
    output_parent: String,
) -> Result<Value, String> {
    let config = state.config.read().await.clone();
    let configured_python_value = config.training.training_python.trim();
    let configured_python = if configured_python_value.to_ascii_lowercase().replace('\\', "/").split('/').any(|part| part == "training_env") {
        ""
    } else {
        configured_python_value
    };
    let project_root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).parent().unwrap_or(Path::new(".")).to_path_buf();
    let (resource_root, bundled_python) = if cfg!(debug_assertions) {
        (
            project_root.join("python"),
            project_root.join("python").join("runtime_bundle").join("training_runtime").join("python").join("python.exe"),
        )
    } else {
        let resource_root = app.path().resource_dir()
            .map_err(|error| command_error_with_detail(AppErrorCode::NotFound, &format!("Не удалось найти каталог ресурсов: {error}")))?;
        let bundled_python = resource_root.join("training-runtime").join("python").join("python.exe");
        (resource_root, bundled_python)
    };
    let workspace = tasks::resolve_workspace(app, &config.workspace_dir)?;
    let managed_site_packages = workspace.join("Training").join("Runtime").join("site-packages");
    let python = if !configured_python.is_empty() {
        configured_python.to_string()
    } else {
        if !bundled_python.is_file() {
            return Err(command_error_with_detail(AppErrorCode::NotFound, "AZI-TRAIN-1001 — В комплекте ASKOZERO отсутствует встроенный Python Runtime. Восстановите установку приложения."));
        }
        if !managed_site_packages.is_dir() {
            return Err(command_error_with_detail(AppErrorCode::NotFound, "AZI-TRAIN-1001 — Среда обучения ещё не подготовлена. Откройте Training и выполните проверку совместимости."));
        }
        bundled_python.to_string_lossy().to_string()
    };
    let script = if cfg!(debug_assertions) {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).parent().unwrap_or(Path::new(".")).join("python").join("lora_adapter_tools.py")
    } else {
        resource_root.join("lora_adapter_tools.py")
    };
    if !script.is_file() {
        return Err(command_error_with_detail(AppErrorCode::NotFound, &format!("Не найден инструмент экспорта адаптера модели: {}", script.display())));
    }
    let mut command = Command::new(&python);
    command.arg(&script).arg(operation)
        .arg("--adapter-path").arg(&adapter_path)
        .arg("--output-parent").arg(&output_parent);
    if let Some(base_model) = base_model.as_deref() {
        command.arg("--base-model").arg(base_model);
    }
    command.env("HF_HUB_OFFLINE", "1")
        .env("TRANSFORMERS_OFFLINE", "1");
    if configured_python.is_empty() {
        command.env("PYTHONPATH", &managed_site_packages)
            .env("HF_HOME", workspace.join("Training").join("ModelCache"))
            .env("HF_HUB_CACHE", workspace.join("Training").join("ModelCache").join("hub"));
    }
    command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let output = tokio::time::timeout(Duration::from_secs(6 * 60 * 60), command.output())
        .await
        .map_err(|_| command_error_with_detail(AppErrorCode::Timeout, "Операция с адаптером модели превысила допустимое время."))?
        .map_err(|error| command_error_with_detail(AppErrorCode::ProcessFailed, &format!("Не удалось запустить инструмент адаптера модели: {error}")))?;
    let stdout = String::from_utf8_lossy(&output.stdout);
    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        let detail = if !stderr.trim().is_empty() { stderr.trim() } else { stdout.trim() };
        return Err(command_error_with_detail(AppErrorCode::ProcessFailed, &format!("Операция с адаптером модели завершилась с кодом {:?}: {}", output.status.code(), detail.chars().take(5000).collect::<String>())));
    }
    let result = stdout.lines().rev()
        .filter_map(|line| serde_json::from_str::<Value>(line).ok())
        .find(|value| value.get("type").and_then(Value::as_str) == Some("result"))
        .ok_or_else(|| command_error_with_detail(AppErrorCode::CorruptData, "Инструмент адаптера модели не вернул структурированный результат."))?;
    Ok(result)
}

#[tauri::command]
async fn export_lora_adapter(
    app: AppHandle,
    state: State<'_, AppState>,
    adapter_path: String,
    output_parent: String,
) -> Result<Value, String> {
    execute_lora_adapter_operation(&app, &state, "export", adapter_path, None, output_parent).await
}

#[tauri::command]
async fn merge_lora_adapter(
    app: AppHandle,
    state: State<'_, AppState>,
    adapter_path: String,
    base_model: String,
    output_parent: String,
) -> Result<Value, String> {
    execute_lora_adapter_operation(&app, &state, "merge", adapter_path, Some(base_model), output_parent).await
}

#[tauri::command]
async fn start_training(app: AppHandle, state: State<'_, AppState>, request: tasks::TrainingRequest) -> Result<String, String> {
    tasks::start_training(app, &state, request).await
}

#[tauri::command]
async fn start_image_generation(app: AppHandle, state: State<'_, AppState>, request: tasks::ImageGenerationRequest) -> Result<String, String> {
    tasks::start_image_generation(app, &state, request).await
}

#[tauri::command]
async fn start_video_generation(app: AppHandle, state: State<'_, AppState>, request: tasks::VideoGenerationRequest) -> Result<String, String> {
    tasks::start_video_generation(app, &state, request).await
}

#[tauri::command]
async fn start_audio_generation(app: AppHandle, state: State<'_, AppState>, request: tasks::AudioGenerationRequest) -> Result<String, String> {
    tasks::start_audio_generation(app, &state, request).await
}

#[tauri::command]
async fn stop_task(state: State<'_, AppState>, task_id: String) -> Result<bool, String> {
    tasks::stop_task(&state, &task_id).await
}

const MAX_PIPELINE_INSPECT_STDOUT_BYTES: usize = 2 * 1024 * 1024;
const MAX_PIPELINE_INSPECT_STDERR_BYTES: usize = 256 * 1024;

async fn read_process_pipe_capped<R>(mut reader: R, max_bytes: usize, stream_name: &str) -> Result<(Vec<u8>, bool), String>
where
    R: AsyncRead + Unpin,
{
    let mut output = Vec::with_capacity(max_bytes.min(64 * 1024));
    let mut chunk = [0u8; 16 * 1024];
    let mut exceeded = false;
    loop {
        let count = reader.read(&mut chunk).await
            .map_err(|error| format!("Не удалось прочитать {stream_name} worker: {error}"))?;
        if count == 0 { break; }
        if !exceeded {
            let keep = count.min(max_bytes.saturating_sub(output.len()));
            output.extend_from_slice(&chunk[..keep]);
            exceeded = keep < count;
        }
        // Drain the remainder after reaching the cap to avoid blocking the child.
    }
    Ok((output, exceeded))
}

fn worker_error_code_from_output(stdout: &[u8]) -> Option<AppErrorCode> {
    let output = String::from_utf8_lossy(stdout);
    for line in output.lines().rev() {
        let Ok(value) = serde_json::from_str::<Value>(line) else { continue; };
        if value.get("type").and_then(Value::as_str) != Some("error") { continue; }
        let explicit_code = value.get("errorCode").and_then(Value::as_str).and_then(AppErrorCode::from_str);
        let code = match explicit_code {
            Some(code) if code != AppErrorCode::Unknown => code,
            _ => value.get("message").and_then(Value::as_str)
                .map(AppErrorCode::classify_message).unwrap_or(AppErrorCode::Unknown),
        };
        return Some(code);
    }
    None
}

fn worker_error_details_from_output(stdout: &[u8], expected_request_id: &str) -> Option<(AppErrorCode, String)> {
    let output = String::from_utf8_lossy(stdout);
    for line in output.lines().rev() {
        let Ok(value) = serde_json::from_str::<Value>(line) else { continue; };
        if value.get("type").and_then(Value::as_str) != Some("error") { continue; }
        if !worker_protocol::is_v1_envelope(&value, Some(expected_request_id)) {
            continue;
        }
        let explicit_code = value.get("errorCode").and_then(Value::as_str).and_then(AppErrorCode::from_str);
        let message = value.get("message").and_then(Value::as_str).unwrap_or("Worker reported an unspecified error.").to_string();
        let code = match explicit_code {
            Some(code) if code != AppErrorCode::Unknown => code,
            _ => AppErrorCode::classify_message(&message),
        };
        return Some((if code == AppErrorCode::Unknown { AppErrorCode::ProcessFailed } else { code }, message));
    }
    None
}

async fn wait_for_bounded_process_output(
    mut child: Child,
    stdout_limit: usize,
    stderr_limit: usize,
) -> Result<(ExitStatus, Vec<u8>, bool, Vec<u8>, bool), String> {
    let stdout = child.stdout.take().ok_or_else(|| "Worker не предоставил поток stdout".to_string())?;
    let stderr = child.stderr.take().ok_or_else(|| "Worker не предоставил поток stderr".to_string())?;
    let (stdout_result, stderr_result, status_result) = tokio::join!(
        read_process_pipe_capped(stdout, stdout_limit, "stdout"),
        read_process_pipe_capped(stderr, stderr_limit, "stderr"),
        child.wait(),
    );
    let (stdout_bytes, stdout_exceeded) = stdout_result?;
    let (stderr_bytes, stderr_exceeded) = stderr_result?;
    let status = status_result.map_err(|error| format!("Не удалось получить статус worker: {error}"))?;
    Ok((status, stdout_bytes, stdout_exceeded, stderr_bytes, stderr_exceeded))
}

const TRAINING_DEMO_SAMPLES: [(&str, &str); 128] = [
    ("Объясни, чем локальная языковая модель отличается от облачного сервиса.", "Локальная модель выполняется на компьютере пользователя. Её данные и вычисления могут оставаться внутри устройства, а доступность не зависит от удалённого API. Облачный сервис выполняет вычисления на инфраструктуре провайдера."),
    ("Чем оперативная память отличается от видеопамяти?", "Оперативная память обслуживает процессы и данные CPU. Видеопамять используется GPU для весов, тензоров и промежуточных результатов. Для локального запуска модели важны оба ресурса."),
    ("Почему модель может не поместиться в VRAM, хотя её файл меньше объёма видеопамяти?", "При запуске нужны не только веса модели, но и KV-кэш, рабочие буферы и память для вычислений. Поэтому размер файла не равен полной потребности в VRAM."),
    ("Что такое формат GGUF?", "GGUF — контейнерный формат для моделей, который хранит веса, метаданные и сведения о токенизаторе. Он широко применяется в экосистеме llama.cpp."),
    ("Что меняет квантование модели?", "Квантование уменьшает точность представления весов, чтобы снизить требования к памяти и ускорить вычисления на подходящем оборудовании. Слишком сильное квантование может ухудшить качество ответов."),
    ("Для чего модели нужен контекст?", "Контекст — это объём токенов, который модель может учитывать в одном запросе. В него входят системные инструкции, история диалога и текущий ввод пользователя."),
    ("Что такое системный промпт?", "Системный промпт задаёт постоянные инструкции модели: роль, стиль, ограничения и правила ответа. Он не заменяет проверку входных данных и безопасность приложения."),
    ("Из каких сообщений обычно состоит ChatML-диалог?", "Чаще всего используются сообщения с ролями system, user и assistant. Каждая запись содержит роль и текстовое содержимое; маркеры границ задаются шаблоном чата токенизатора."),
    ("Чем JSONL отличается от обычного JSON-массива?", "В JSONL каждая строка является отдельным JSON-значением. Это удобно для потоковой обработки больших датасетов без загрузки всего файла в память."),
    ("Что нужно проверить перед использованием JSONL-датасета?", "Нужно проверить кодировку UTF-8, корректность каждой строки, наличие обучающего текста, допустимую структуру сообщений и отсутствие пустых или повреждённых примеров."),
    ("Почему дублирующиеся примеры вредны для обучения?", "Повторы искусственно увеличивают вес одних и тех же формулировок. Модель может переобучиться на повторяющихся ответах и хуже обобщать на новые запросы."),
    ("Для чего датасет делят на обучающую и проверочную части?", "Обучающая часть обновляет параметры адаптера. Проверочная часть помогает отслеживать качество на примерах, которые не использовались для обновления весов."),
    ("Что делает случайное зерно в обучении?", "Случайное зерно задаёт начальное состояние генераторов случайных чисел. При одинаковых условиях оно помогает воспроизводить порядок перемешивания и другие случайные операции."),
    ("Что означает одна эпоха обучения?", "Одна эпоха — это один полный проход по всем обучающим примерам. Несколько эпох дают модели дополнительные проходы, но чрезмерное число эпох повышает риск переобучения."),
    ("Что такое размер пакета в обучении?", "Размер пакета показывает, сколько примеров обрабатывается вместе перед обновлением параметров. Больший пакет обычно требует больше памяти."),
    ("Для чего нужно накопление градиента?", "Накопление градиента объединяет вклад нескольких небольших пакетов перед обновлением весов. Это позволяет имитировать больший эффективный пакет без одновременного размещения всех примеров в памяти."),
    ("Как влияет слишком высокая скорость обучения?", "Слишком высокая скорость обучения может вызывать нестабильные скачки ошибки и мешать сходимости. Слишком низкая скорость замедляет обучение и может не дать заметного улучшения за ограниченное число эпох."),
    ("Что такое адаптерное обучение?", "Адаптерное обучение добавляет к базовой модели компактный набор обучаемых параметров. Это позволяет создавать отдельный обученный вариант, не перезаписывая исходные веса модели."),
    ("Чем адаптер отличается от базовой модели?", "Адаптер содержит только дополнительные обученные параметры. Для ответа обычно нужна совместимая базовая модель, к которой адаптер подключается при загрузке."),
    ("Изменяет ли обучение адаптера исходные файлы базовой модели?", "Обучение сохраняет адаптер отдельно и не должно перезаписывать файлы базовой модели. Исходная модель остаётся основой для последующей загрузки адаптера."),
    ("Зачем сохранять контрольные точки обучения?", "Контрольные точки позволяют продолжить прерванный эксперимент и восстановить состояние оптимизатора и обучаемых параметров, если формат тренера это поддерживает."),
    ("Что показывает значение loss?", "Loss — численная оценка ошибки на выбранных примерах. В динамике она помогает наблюдать обучение, но сама по себе не доказывает, что ответы стали полезнее."),
    ("Для чего нужны контрольные точки градиентов?", "Gradient checkpointing сохраняет часть промежуточных данных и пересчитывает некоторые операции при обратном проходе. Это уменьшает расход памяти ценой дополнительного времени."),
    ("Чем обучение на CPU отличается от обучения на GPU?", "CPU-режим выполняет вычисления на процессоре и часто совместим с большим числом систем, но может быть медленным. GPU может ускорить матричные операции, если память и программный стек подходят."),
    ("Что означает ошибка нехватки памяти при генерации?", "OOM означает, что процессу не удалось выделить требуемую память. Нужно уменьшить контекст или размер пакета, освободить ресурсы либо выбрать более компактную модель."),
    ("Почему нельзя автоматически завершать все Python-процессы при OOM?", "Другие Python-процессы могут выполнять обучение, обработку медиа или пользовательские задачи. Восстановление должно останавливать только тот процесс, которым владеет соответствующий менеджер."),
    ("Когда Worker можно считать готовым?", "Worker готов только после успешного рукопожатия, проверки версии протокола и подтверждения обязательных возможностей. Сам факт создания процесса не означает готовность."),
    ("Зачем каждому запросу нужен requestId?", "requestId связывает ответ и события с исходным запросом. Это помогает отличать параллельные операции и не применять устаревшие результаты к новому состоянию интерфейса."),
    ("Почему ошибки Worker должны иметь машинный код и пояснение?", "Машинный код нужен для стабильной обработки программой, а пояснение — для диагностики человеком. Пользовательский интерфейс может переводить заголовок, сохраняя техническую причину."),
    ("Что следует записывать в диагностический журнал?", "Журнал должен содержать этап операции, время, код ошибки и безопасные технические детали. Секреты, API-ключи и содержимое приватных файлов записывать нельзя."),
    ("Зачем SQLite использует транзакции?", "Транзакция объединяет связанные изменения: они фиксируются целиком либо откатываются. Это помогает избежать частично сохранённой истории после сбоя."),
    ("Почему миграция старой истории должна иметь резервную копию?", "Резервная копия позволяет восстановить исходные данные, если новая схема несовместима или процесс миграции прервался. Источник нельзя удалять до подтверждения успешного импорта."),
    ("Что означает принцип offline-first?", "Приложение должно выполнять основные локальные функции без обязательного облачного сервиса. Сетевые возможности могут быть дополнительными и явно обозначенными."),
    ("Почему локальный API следует привязывать к 127.0.0.1?", "Адрес 127.0.0.1 ограничивает прослушивание локальной петлёй. Это снижает риск случайно открыть API другим устройствам в сети."),
    ("Где безопаснее хранить API-ключ для внешнего провайдера?", "Ключ лучше хранить в переменной окружения или защищённом системном хранилище. Не следует помещать секрет в URL, исходный код или обычный журнал."),
    ("Как правильно обрабатывать пути Windows с пробелами?", "Путь следует передавать отдельным аргументом процесса через API запуска, а не собирать в строку командной оболочки. Тогда пробелы не разделят один путь на несколько аргументов."),
    ("Для чего нужна атомарная запись конфигурации?", "Атомарная запись сначала создаёт временный файл, сбрасывает данные на диск и затем заменяет целевой файл. Это уменьшает риск оставить обрезанную конфигурацию при аварийном завершении."),
    ("Зачем проверять SHA-256 файла модели?", "SHA-256 позволяет сравнить фактическое содержимое файла с известной контрольной суммой. Совпадение подтверждает целостность относительно этой суммы, но не гарантирует безопасность источника."),
    ("Почему некоторые модели состоят из нескольких GGUF-фрагментов?", "Большие модели могут быть разделены на несколько файлов-шардов. Для корректной загрузки должны присутствовать все части одного набора и согласованные метаданные."),
    ("Для чего модели нужен токенизатор?", "Токенизатор преобразует текст в последовательность токенов и обратно. Неподходящий или отсутствующий токенизатор может сделать загрузку или генерацию некорректной."),
    ("Что означает архитектура модели в её метаданных?", "Архитектура описывает тип нейросетевого блока и ожидаемую структуру параметров. Runtime должен поддерживать эту архитектуру, иначе файл может быть найден, но не загружен."),
    ("Почему перед обучением нужно проверить совместимость базовой модели?", "Тренер должен подтвердить поддержку архитектуры, токенизатора, формата весов и требуемых библиотек. Наличие папки модели само по себе недостаточно."),
    ("Что такое tool calling?", "Tool calling позволяет модели предложить структурированный вызов инструмента. Приложение должно проверить аргументы и разрешения, выполнить разрешённое действие и вернуть результат модели."),
    ("Что такое RAG?", "Retrieval-Augmented Generation сначала ищет релевантные фрагменты в источниках, а затем передаёт их модели как контекст. Это помогает отвечать по документам без обязательного переобучения модели."),
    ("Зачем документам в RAG нужны метаданные?", "Метаданные позволяют фильтровать результаты по источнику, дате, типу и другим признакам. Они также помогают показывать происхождение найденного фрагмента."),
    ("Почему задачу генерации нужно уметь отменять?", "Отмена освобождает ресурсы и даёт пользователю контроль над долгими операциями. UI должен передавать отмену конкретному запросу и дождаться подтверждения остановки."),
    ("Чем пауза отличается от отмены задачи?", "Пауза временно приостанавливает задачу с возможностью продолжения, если движок поддерживает сохранение состояния. Отмена завершает текущую задачу и не обещает продолжение."),
    ("Что должен делать менеджер после неожиданного завершения Worker?", "Менеджер должен зафиксировать код завершения и диагностические данные, перевести Worker в состояние ошибки и освободить принадлежащие ему ресурсы. Повторный запуск должен быть контролируемым."),
    ("Почему занятый порт нельзя просто объявить свободным?", "Порт может использовать другой процесс. Перед запуском следует проверить доступность порта и не завершать неизвестный процесс только ради освобождения номера."),
    ("Как приложение должно реагировать на отказ в доступе к папке?", "Нужно показать путь и понятную причину отказа, предложить выбрать другую папку или исправить права. Нельзя молча переключать пользователя на неизвестное место хранения."),
    ("Что такое резервный перевод в интерфейсе?", "Fallback — это заранее определённая строка или базовый язык, который используется, когда перевод отсутствует. Он не должен оставлять пользователю ключ локализации вместо текста."),
    ("Почему интерфейс должен отделять состояние от отображения?", "Состояние хранит факты операции, например running или error. Компоненты отображают это состояние; разделение снижает вероятность рассинхронизации и дублирующей логики."),
    ("Для чего нужен единый корень пользовательских данных?", "Единый корень упрощает резервное копирование, перенос и контроль свободного места. Пути моделей, истории, датасетов и результатов должны вычисляться из выбранного корня предсказуемо."),
    ("Почему кэш должен иметь ограничение размера?", "Без лимита кэш может занять весь диск. Нужны понятные правила очистки и защита активных файлов, которые используются работающими процессами."),
    ("Как локальное приложение может защитить приватность пользователя?", "Оно должно избегать необъявленной отправки данных в сеть, хранить секреты отдельно от журналов, показывать удалённые подключения и давать пользователю контроль над файлами."),
    ("Что должно содержать обнаружение оборудования?", "Полезный отчёт содержит CPU, RAM, GPU, VRAM, диски и источник каждого значения. Неизвестные значения следует помечать как неизвестные, а не заменять догадками."),
    ("Что делать, если драйвер не сообщает доступную видеопамять?", "Нужно явно показать, что VRAM не определена, и не выдавать оценку за точное измерение. Пользователь может проверить драйвер или выбрать консервативный режим запуска."),
    ("Что означает число GPU layers в llama.cpp?", "GPU layers задаёт, сколько слоёв модели движок пытается разместить на GPU. Максимальное значение зависит от архитектуры, размера модели и доступной видеопамяти."),
    ("Для чего в локальном рантайме используется mmap?", "Memory mapping позволяет отображать файл модели в виртуальное адресное пространство процесса. Фактическое использование RAM и поведение дискового ввода зависят от ОС и режима запуска."),
    ("Когда можно включать Flash Attention?", "Flash Attention можно включать только если конкретный движок, модель и устройство поддерживают эту функцию. Наличие одноимённого флага в интерфейсе не доказывает поддержку."),
    ("Что такое speculative decoding?", "Speculative decoding использует вспомогательную модель для предложения токенов, которые затем проверяет основная модель. Ускорение зависит от совместимости моделей и реализации движка."),
    ("Почему нельзя автоматически включать неподдерживаемые параметры запуска?", "Неподдерживаемые флаги могут вызвать отказ запуска или незаметно изменить поведение. Приложение должно проверять возможности движка и передавать только объявленные параметры."),
    ("Как проверить совместимость адаптера с базовой моделью?", "Нужно проверить идентификатор или конфигурацию базовой модели, архитектуру, целевые слои и метаданные адаптера. Совпадение имени файла адаптера недостаточно."),
    ("Почему отчёт обучения нужно хранить рядом с адаптером?", "Отчёт связывает адаптер с исходной моделью, датасетом, настройками, метриками и временем запуска. Это помогает воспроизвести эксперимент и оценить происхождение результата."),
    ("Как отличить точное измерение VRAM от приблизительной оценки Windows?", "Точное значение должно поступать от драйвера или API вычислительного устройства. Значения WMI и CIM могут описывать объём адаптера, а не реально доступную память. Интерфейс должен указывать источник и степень надёжности каждого показателя."),
    ("Почему свободная оперативная память меняется во время работы приложения?", "Операционная система распределяет память между процессами и файловым кэшем. Поэтому доступный объём меняется при запуске моделей, открытии программ и чтении файлов. Для оценки запуска нужно использовать актуальный снимок, а не одно измерение."),
    ("Как понять, что модель использует именно выбранный GPU?", "Проверьте устройство в журнале запуска и подтвердите активность через инструменты драйвера или мониторинг GPU. Одного названия устройства в настройках недостаточно: сервер мог не поддержать нужный backend или загрузить часть вычислений на CPU."),
    ("Почему одинаковая модель может работать с разной скоростью на разных компьютерах?", "На скорость влияют архитектура процессора и видеокарты, пропускная способность памяти, тип накопителя, квантование, размер контекста и параметры пакета. Также важны версии драйвера и вычислительного движка."),
    ("Что такое пропускная способность памяти и почему она важна для LLM?", "Пропускная способность показывает, сколько данных память может передать за секунду. При генерации токенов модель многократно читает веса, поэтому быстрая память часто влияет на скорость сильнее, чем пиковая вычислительная мощность."),
    ("Как выбрать квантование для локальной модели?", "Начните с варианта, который помещается в доступную память с запасом на контекст и рабочие буферы. Более точные варианты обычно требуют больше памяти. Сравните качество и скорость на нескольких одинаковых запросах, а не только размер файлов."),
    ("Почему увеличение контекста повышает потребление памяти?", "Чем больше токенов нужно хранить для текущего диалога, тем больше памяти занимает KV-кэш. Его размер зависит от архитектуры, числа слоёв, голов внимания, точности кэша и длины контекста."),
    ("Чем prompt отличается от completion в обучающем наборе?", "Prompt содержит входную инструкцию или запрос, а completion — ожидаемый ответ. В формате сообщений эти части могут быть представлены ролями user и assistant. Важно, чтобы выбранный формат соответствовал парсеру тренера."),
    ("Почему в ChatML важны роли сообщений?", "Роль сообщает модели, кто произвёл текст: system, user или assistant. Если роли перепутаны или отсутствуют, обучающий пример может передавать неверную структуру диалога и ухудшать результат."),
    ("Как определить, что строка JSONL повреждена?", "Каждую строку нужно отдельно разобрать JSON-парсером и проверить обязательные поля и типы значений. Некорректная кавычка, запятая, кодировка или незакрытая структура сделает строку ошибочной."),
    ("Что делать с пустыми примерами в датасете?", "Пустые сообщения не несут обучающего сигнала и могут нарушить батчинг или маскирование токенов. Такие записи лучше отклонять при проверке и показывать их номера, чтобы пользователь мог исправить источник."),
    ("Почему полезно проверять дубли до обучения?", "Дубли могут сместить распределение данных и заставить модель многократно повторять один ответ. Проверка точных и близких повторов помогает обнаружить случайное копирование и снизить переобучение."),
    ("Чем валидационная ошибка отличается от обучающей?", "Обучающая ошибка измеряется на данных, которые обновляют параметры. Валидационная оценивает примеры, не участвовавшие в обновлении. Если первая снижается, а вторая растёт, это может указывать на переобучение."),
    ("Почему маленькая проверочная выборка даёт нестабильные метрики?", "На нескольких примерах один необычный ответ сильно меняет среднее значение ошибки. Поэтому маленькая выборка подходит для smoke-проверки пайплайна, но не для надёжного сравнения качества моделей."),
    ("Как оценивать качество обученного варианта кроме значения loss?", "Проверьте результат на отдельном наборе запросов, сравните ответы с базовой моделью и оцените точность, полноту и следование инструкциям. Loss помогает отслеживать ход обучения, но не заменяет проверку ответов человеком."),
    ("Почему слишком много эпох может навредить адаптеру?", "При чрезмерном числе проходов адаптер начинает запоминать формулировки обучающих примеров вместо полезных закономерностей. Смотрите на валидационную ошибку и тестируйте ответы на новых запросах."),
    ("Что такое эффективный размер пакета?", "Эффективный размер пакета обычно равен размеру одного пакета, умноженному на число шагов накопления градиента. Он влияет на статистику обновлений, но фактическую пиковую память определяет и размер каждого отдельного пакета."),
    ("Почему градиентный checkpointing замедляет обучение?", "Вместо хранения всех промежуточных активаций тренер сохраняет только контрольные точки и повторно вычисляет часть операций при обратном проходе. Это экономит память, но увеличивает вычисления."),
    ("Почему ограничение доли VRAM не гарантирует отсутствие OOM?", "Лимит PyTorch ограничивает часть выделений конкретного процесса, но драйвер, другие программы и некоторые внешние библиотеки используют ту же видеопамять. Для безопасного запуска нужен дополнительный запас."),
    ("Можно ли обучать Native Trainer на нескольких видеокартах одновременно?", "Текущая реализация Native Trainer выбирает одно CUDA-устройство для модели. Несколько GPU не объединяются в общий пул и не делят веса между собой. Для такого режима нужна отдельная распределённая реализация."),
    ("Как CPU участвует в обучении, если модель загружается на GPU?", "CPU подготавливает данные, токенизирует тексты, управляет процессом и подаёт пакеты на устройство. Это не означает, что веса модели автоматически делятся между CPU и GPU."),
    ("Почему нельзя обещать поддержку AMD GPU только по названию видеокарты?", "Поддержка зависит от сборки PyTorch, драйвера и вычислительного backend. Наличие AMD GPU само по себе не означает, что текущий Native Trainer может выполнять на ней CUDA-операции."),
    ("Что означает автоматический выбор вычислительного устройства?", "Автоматический режим выбирает только устройство, которое обнаружено и поддерживается установленной средой. Если доступна CUDA, может быть выбрана первая подходящая карта; иначе используется CPU. Недоступное устройство нельзя подменять молча."),
    ("Почему следует указывать число потоков CPU?", "Количество потоков влияет на параллельную подготовку данных и CPU-операции. Автоматический режим обычно подходит большинству пользователей, а ручное ограничение помогает оставить ресурсы другим программам."),
    ("Как безопасно продолжить обучение после сбоя?", "Используйте только контрольную точку, созданную тем же тренером и совместимую с базовой моделью. Проверьте целостность файлов и состояние оптимизатора. Если чекпоинт неполный, начните новый запуск и сохраните исходный результат."),
    ("Почему нельзя перезаписывать существующий каталог адаптера?", "Новый запуск должен сохраняться в отдельной папке с уникальным идентификатором. Это защищает предыдущие результаты от потери и позволяет сравнить несколько экспериментов."),
    ("Что должно быть в отчёте обучения?", "Отчёт должен содержать идентификатор базовой модели, путь и контрольную сумму датасета, конфигурацию обучения, устройство, параметры запуска, метрики, время выполнения и статус завершения."),
    ("Зачем хранить хэш базовой модели в метаданных адаптера?", "Хэш помогает проверить, что адаптер используется с теми же файлами модели, на которых он обучался. Название каталога может совпадать у разных версий, поэтому одного имени недостаточно."),
    ("Как понять, что адаптер модели не загрузился?", "Проверьте журнал сервера, статус адаптера и фактическую генерацию. Ошибка загрузки часто связана с несовпадением архитектуры, целевых модулей или базовой модели. Наличие файла адаптера не подтверждает его применение."),
    ("Почему после подключения адаптера ответы могут почти не измениться?", "Адаптер мог быть обучен на малом или слабом наборе данных, иметь низкий вклад или не применяться сервером. Сравните один и тот же тестовый набор с адаптером и без него и проверьте журнал загрузки."),
    ("Чем проверка совместимости отличается от пробной генерации?", "Проверка совместимости анализирует конфигурацию, файлы и доступные функции. Пробная генерация запускает реальный запрос и подтверждает, что модель смогла ответить. Эти проверки подтверждают разные этапы."),
    ("Почему список моделей не доказывает, что модель загружена в память?", "Многие серверы возвращают каталог доступных моделей независимо от фактической загрузки весов. Чтобы подтвердить готовность, нужно проверить состояние процесса или выполнить запрос к модели."),
    ("Почему обновление списка моделей не должно запускать сервер?", "Обновление списка — это проверка доступности и чтение каталога. Запуск или остановка сервера должны быть отдельными явными действиями, иначе обновление неожиданно меняет состояние компьютера."),
    ("Что такое локальный endpoint?", "Endpoint — адрес и настройки подключения к модели или серверу. Он может указывать на локальный процесс или удалённый сервис. В профиле следует явно показывать адрес и способ аутентификации."),
    ("Почему ключ API лучше задавать через переменную окружения?", "Переменная окружения отделяет секрет от обычных настроек подключения. Приложение хранит только имя переменной, а сам ключ получает во время запроса. Значение секрета не следует писать в журнал."),
    ("Зачем ограничивать локальный API адресом 127.0.0.1?", "Привязка к 127.0.0.1 делает сервис доступным только с этого компьютера через loopback-интерфейс. Привязка ко всем сетевым адресам может открыть API другим устройствам и требует отдельной защиты."),
    ("Почему нельзя автоматически доверять неизвестному workflow-файлу?", "Workflow может содержать пути, удалённые ссылки или операции, влияющие на локальные файлы и серверы. Перед запуском следует проверить его структуру, необходимые узлы и происхождение."),
    ("Как безопасно отменять долгую генерацию?", "Отмена должна адресоваться конкретному идентификатору задачи. Менеджер сообщает движку об остановке, дожидается завершения процесса и освобождает только ресурсы, которыми владеет эта задача."),
    ("Почему после закрытия окна нельзя оставлять фоновые процессы без статуса?", "Пользователь должен видеть, какие процессы продолжили работу и какие остановлены. Иначе сервер может занимать память и порт, а следующий запуск приложения ошибочно сочтёт его состояние неизвестным."),
    ("Как отличить управляемый сервер от внешнего процесса?", "Управляемый сервер запущен менеджером приложения и связан с сохранённым идентификатором процесса. Внешний сервер обнаруживается по адресу или порту, но приложение не должно считать, что может безопасно его завершить."),
    ("Что делать, если порт сервера занят другим приложением?", "Сначала определите владельца порта и проверьте, является ли это уже настроенным сервером. Не завершайте незнакомый процесс автоматически. Можно выбрать другой свободный порт или подключиться к существующему сервису."),
    ("Почему путь Windows нужно передавать отдельным аргументом процесса?", "Путь может содержать пробелы, скобки и символы Unicode. Передача отдельным аргументом защищает его от разделения оболочкой и снижает риск запуска не той команды."),
    ("Зачем приложение проверяет существование файла до запуска?", "Ранняя проверка помогает показать понятную ошибку до создания процесса. Но после неё файл всё равно может исчезнуть или стать недоступным, поэтому ошибки самого запуска и чтения тоже нужно обрабатывать."),
    ("Почему нельзя хранить единственную копию истории чата в оперативной памяти?", "После закрытия или сбоя содержимое памяти теряется. Локальная база данных позволяет фиксировать сообщения на диск и восстанавливать разговор при следующем запуске."),
    ("Для чего нужна миграция схемы SQLite?", "При обновлении приложения структура таблиц может меняться. Версионированная миграция переводит базу из старой схемы в новую, сохраняя пользовательские записи и позволяя обнаруживать несовместимые версии."),
    ("Почему миграция должна выполняться в транзакции?", "Если миграция прервётся посередине, частично изменённая база может перестать открываться. Транзакция фиксирует полный набор изменений или откатывает их при ошибке."),
    ("Как избежать потери данных при обновлении приложения?", "Сначала создайте резервную копию пользовательских данных, затем выполните миграцию и проверку целостности. Не удаляйте исходные файлы до подтверждения, что новая версия успешно прочитала импортированные записи."),
    ("Почему настройки и история должны храниться отдельно от каталога установки?", "Каталог установки может заменяться при обновлении или требовать прав администратора. Отдельный пользовательский каталог позволяет сохранять чаты, модели, конфигурацию и адаптеры независимо от версии программы."),
    ("Как выбрать место для хранения крупных моделей?", "Учитывайте свободное пространство, скорость чтения и надёжность диска. Путь должен быть постоянным и доступным приложению. Не размещайте модели в временном каталоге, который система может очистить."),
    ("Что делать, если диск почти заполнен во время обучения?", "Остановите новые задачи и проверьте размер логов, чекпоинтов и кэша. Не удаляйте файлы активного процесса. Освободите место безопасно и проверьте, что предыдущий адаптер или чекпоинт сохранился полностью."),
    ("Зачем проверять целостность скачанной модели?", "Хэш позволяет обнаружить неполную или изменённую загрузку. Если опубликована контрольная сумма, сравните её с локальным файлом. При несовпадении не используйте файл до повторной проверки источника."),
    ("Как приложение должно показывать неизвестные значения оборудования?", "Неизвестный показатель следует отображать как не определённый и указывать источник или причину. Подставлять ноль или приблизительную оценку без пометки опасно, потому что пользователь может принять её за точное измерение."),
    ("Почему данные о GPU могут отличаться между разными инструментами?", "Инструменты могут измерять общую память адаптера, выделенную память процесса или доступный объём. Сравнивать их можно только если ясно, что именно показывает каждый источник и когда сделан снимок."),
    ("Зачем приложению нужен диагностический журнал, если есть уведомления?", "Уведомление кратко сообщает результат, а журнал хранит этапы и техническую причину. Вместе они помогают понять, где произошёл сбой, не перегружая основной интерфейс деталями."),
    ("Почему журнал не должен сохранять API-ключи?", "Журнал может быть отправлен в поддержку или приложен к отчёту. Секреты нужно маскировать до записи, иначе диагностический файл станет источником утечки доступа."),
    ("Как отличить ошибку конфигурации от ошибки запуска?", "Ошибка конфигурации возникает до старта процесса из-за неверных значений или отсутствующего пути. Ошибка запуска появляется при создании процесса, загрузке библиотек или инициализации движка. Журнал должен указывать этап."),
    ("Почему повторный запуск после сбоя должен быть явным?", "Автоматический перезапуск может повторно вызвать нехватку памяти или бесконечный цикл ошибок. Пользователь должен видеть причину и решать, когда повторить запуск и какие параметры изменить."),
    ("Как проверить, что приложение действительно работает офлайн?", "Отключите сеть и проверьте основные локальные сценарии: открыть историю, загрузить уже установленную модель и выполнить генерацию. Отдельно убедитесь, что приложение не делает обязательные облачные запросы для этих функций."),
    ("Почему настройки приватности должны объяснять, куда уходят данные?", "Пользователь должен понимать, остаются ли запросы на компьютере или отправляются удалённому провайдеру. Название переключателя без понятного описания не даёт осознанного согласия."),
    ("Что означает совместимость модели с конкретным runtime?", "Runtime должен поддерживать формат весов, архитектуру, токенизатор и требуемые операции модели. Совпадение расширения файла или успешное обнаружение папки не гарантирует загрузку."),
    ("Почему обновление движка может изменить результаты запуска модели?", "Новая версия движка может менять поддержку архитектур, значения параметров и способы размещения памяти. После обновления нужно повторить проверку совместимости и короткий тест генерации."),
    ("Как правильно сравнивать две конфигурации запуска?", "Меняйте по одному параметру и используйте одинаковую модель, контекст и набор запросов. Записывайте время загрузки, скорость генерации и расход памяти. Иначе нельзя понять, какой параметр повлиял на результат."),
    ("Почему пользователь должен видеть фактический размер созданного датасета?", "Запрошенное количество не доказывает, сколько записей удалось сохранить. После создания нужно пересчитать строки, проверить формат и показать реальный результат вместе с путём файла."),
    ("Что делать, если созданный датасет не проходит проверку?", "Сохраните путь к файлу и сообщение валидатора. Проверьте количество строк, формат сообщений, пустые поля и дубли. Не запускайте обучение, пока валидатор не подтвердит пригодность данных.")
];

fn build_training_demo_dataset_rows(example_count: usize, start_index: usize) -> Result<Vec<Value>, String> {
    if !(1..=TRAINING_DEMO_SAMPLES.len()).contains(&example_count) {
        return Err(format!("Количество примеров должно быть от 1 до {}.", TRAINING_DEMO_SAMPLES.len()));
    }
    let mut rows = Vec::with_capacity(example_count);
    // A stride coprime to 128 walks the complete bank without duplicates.
    for position in 0..example_count {
        let index = (start_index + position * 7) % TRAINING_DEMO_SAMPLES.len();
        let (prompt, answer) = TRAINING_DEMO_SAMPLES[index];
        rows.push(serde_json::json!({"messages": [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": answer}
        ]}));
    }
    Ok(rows)
}

#[tauri::command]
async fn create_training_demo_dataset(
    app: AppHandle,
    state: State<'_, AppState>,
    example_count: u32,
) -> Result<Value, String> {
    let requested = usize::try_from(example_count)
        .map_err(|_| error::command_error(AppErrorCode::InvalidInput))?;
    if requested == 0 || requested > TRAINING_DEMO_SAMPLES.len() {
        return Err(error::command_error_with_detail(
            AppErrorCode::InvalidInput,
            &format!("Requested {requested} examples; supported range is 1–{}.", TRAINING_DEMO_SAMPLES.len()),
        ));
    }
    let config = state.config.read().await.clone();
    let workspace = tasks::resolve_workspace(&app, &config.workspace_dir)?;
    let directory = workspace.join("Training").join("Datasets");
    std::fs::create_dir_all(&directory)
        .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not create training dataset folder: {error}")))?;

    let dataset_id = Uuid::new_v4();
    let start_index = dataset_id.as_bytes()[0] as usize % TRAINING_DEMO_SAMPLES.len();
    let rows = build_training_demo_dataset_rows(requested, start_index)?;
    let file_name = format!("asko_demo_chatml_{}.jsonl", dataset_id.simple());
    let path = directory.join(&file_name);
    let temporary_path = directory.join(format!(".{file_name}.tmp"));
    let write_result = (|| -> Result<(), String> {
        use std::io::Write;
        let mut file = std::fs::OpenOptions::new().write(true).create_new(true).open(&temporary_path)
            .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not create temporary dataset: {error}")))?;
        for row in &rows {
            serde_json::to_writer(&mut file, row)
                .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not serialize ChatML row: {error}")))?;
            file.write_all(b"\n")
                .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not finish JSONL row: {error}")))?;
        }
        file.flush().and_then(|_| file.sync_all())
            .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not flush dataset: {error}")))?;
        drop(file);
        std::fs::rename(&temporary_path, &path)
            .map_err(|error| error::command_error_with_detail(AppErrorCode::WriteFailed, &format!("Could not publish dataset file: {error}")))?;
        Ok(())
    })();
    if write_result.is_err() { let _ = std::fs::remove_file(&temporary_path); }
    write_result?;

    Ok(serde_json::json!({
        "path": path.to_string_lossy(),
        "examples": rows.len(),
        "invalid": 0,
        "format": "chatml"
    }))
}

#[cfg(test)]
mod training_demo_dataset_tests {
    use super::{build_training_demo_dataset_rows, TRAINING_DEMO_SAMPLES};
    use std::collections::HashSet;

    #[test]
    fn demo_sample_bank_contains_one_hundred_twenty_eight_unique_questions_and_answers() {
        assert_eq!(TRAINING_DEMO_SAMPLES.len(), 128);
        let questions: HashSet<_> = TRAINING_DEMO_SAMPLES.iter().map(|(question, _)| *question).collect();
        let answers: HashSet<_> = TRAINING_DEMO_SAMPLES.iter().map(|(_, answer)| *answer).collect();
        assert_eq!(questions.len(), TRAINING_DEMO_SAMPLES.len());
        assert_eq!(answers.len(), TRAINING_DEMO_SAMPLES.len());
    }

    #[test]
    fn generated_chatml_rows_match_requested_count_without_duplicate_questions() {
        for count in [1, 12, 24, 48, 64, 96, 128] {
            let rows = build_training_demo_dataset_rows(count, 13).expect("valid dataset size");
            assert_eq!(rows.len(), count);
            let questions: HashSet<_> = rows.iter().map(|row| row["messages"][0]["content"].as_str().unwrap()).collect();
            assert_eq!(questions.len(), count);
            assert!(rows.iter().all(|row| row["messages"][1]["role"] == "assistant"));
        }
    }

    #[test]
    fn generated_dataset_rejects_empty_or_oversized_requests() {
        assert!(build_training_demo_dataset_rows(0, 0).is_err());
        assert!(build_training_demo_dataset_rows(129, 0).is_err());
        assert!(build_training_demo_dataset_rows(128, 0).is_ok());
    }
}

fn training_picker_start_directory(current_path: Option<&str>) -> Option<PathBuf> {
    let candidate = current_path.map(str::trim).filter(|value| !value.is_empty()).map(PathBuf::from);
    let start = candidate.and_then(|path| {
        if path.is_dir() {
            path.parent().map(Path::to_path_buf).or(Some(path))
        } else {
            path.parent().map(Path::to_path_buf)
        }
    }).filter(|path| path.is_dir());
    start.or_else(|| std::env::current_dir().ok())
}

/// Opens an OS-native, parented file/folder dialog for the Training page.
/// The result is a real filesystem path; cancellation is returned as `None`.
#[tauri::command]
async fn pick_training_path(
    window: tauri::WebviewWindow,
    kind: String,
    current_path: Option<String>,
    title: String,
) -> Result<Option<String>, String> {
    use tauri_plugin_dialog::DialogExt;

    let kind = kind.trim().to_ascii_lowercase();
    let title = title.trim();
    if title.is_empty() || title.len() > 160 {
        return Err("The file dialog title is invalid.".to_string());
    }

    let mut dialog = window.dialog().file().set_parent(&window).set_title(title);
    if let Some(directory) = training_picker_start_directory(current_path.as_deref()) {
        dialog = dialog.set_directory(directory);
    }

    let selected = match kind.as_str() {
        "model_folder" => dialog.blocking_pick_folder(),
        "training_script" => dialog.add_filter("Python training scripts", &["py", "pyw"]).blocking_pick_file(),
        "dataset" => dialog.add_filter("Training datasets (JSON / JSONL)", &["json", "jsonl"]).blocking_pick_file(),
        _ => return Err("Unknown Training file-picker kind.".to_string()),
    };

    let Some(selected) = selected else { return Ok(None); };
    let path = selected.into_path().map_err(|error| format!("Could not resolve the selected path: {error}"))?;
    match kind.as_str() {
        "model_folder" if !path.is_dir() => return Err("The selected model path is not a folder.".to_string()),
        "training_script" => {
            let extension = path.extension().and_then(|value| value.to_str()).unwrap_or_default().to_ascii_lowercase();
            if !path.is_file() || !matches!(extension.as_str(), "py" | "pyw") {
                return Err("Choose an existing Python training script (.py or .pyw).".to_string());
            }
        }
        "dataset" => {
            let extension = path.extension().and_then(|value| value.to_str()).unwrap_or_default().to_ascii_lowercase();
            if !path.is_file() || !matches!(extension.as_str(), "json" | "jsonl") {
                return Err("Choose an existing JSON or JSONL dataset file.".to_string());
            }
        }
        _ => {}
    }
    Ok(Some(path.to_string_lossy().to_string()))
}

#[cfg(test)]
mod training_picker_path_tests {
    use super::training_picker_start_directory;

    #[test]
    fn picker_starts_in_the_previous_selection_parent_directory() {
        let root = std::env::temp_dir().join(format!("asko-training-picker-{}", uuid::Uuid::new_v4()));
        let model = root.join("model");
        std::fs::create_dir_all(&model).expect("create test model directory");
        let model_text = model.to_string_lossy().to_string();
        assert_eq!(training_picker_start_directory(Some(&model_text)), Some(root.clone()));

        let dataset = root.join("train.jsonl");
        std::fs::write(&dataset, b"{}\n").expect("create test dataset file");
        let dataset_text = dataset.to_string_lossy().to_string();
        assert_eq!(training_picker_start_directory(Some(&dataset_text)), Some(root.clone()));
        assert!(training_picker_start_directory(None).is_some());

        std::fs::remove_dir_all(root).expect("remove test picker directory");
    }
}


#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct TrainingDiscoveryItem {
    path: String,
    name: String,
    kind: String,
    details: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct TrainingDiscoveryResult {
    root: String,
    items: Vec<TrainingDiscoveryItem>,
    scanned_directories: usize,
    reached_limit: bool,
}

#[tauri::command]
async fn discover_training_resources(root_path: String) -> Result<TrainingDiscoveryResult, String> {
    let root = PathBuf::from(root_path.trim());
    if root.as_os_str().is_empty() || !root.is_dir() {
        return Err("Choose an accessible search folder first.".into());
    }
    tokio::task::spawn_blocking(move || {
        const MAX_DIRS: usize = 80_000;
        const MAX_ITEMS: usize = 500;
        const SKIP: &[&str] = &["$recycle.bin", "system volume information", "windows", "windowsapps", "node_modules", ".git", "__pycache__", ".venv", "venv", "target", "proc", "sys", "dev"];
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(20);
        let mut stack = vec![root.clone()];
        let mut visited = std::collections::HashSet::new();
        let mut items = Vec::new();
        let mut scanned = 0usize;
        let mut reached_limit = false;
        while let Some(dir) = stack.pop() {
            if std::time::Instant::now() >= deadline { reached_limit = true; break; }
            let key = dir.to_string_lossy().to_lowercase();
            if !visited.insert(key) { continue; }
            scanned += 1;
            if scanned > MAX_DIRS { reached_limit = true; break; }
            let Ok(entries) = std::fs::read_dir(&dir) else { continue; };
            let mut has_config = false;
            let mut has_weights = false;
            let mut files = Vec::new();
            for entry in entries.flatten() {
                if std::time::Instant::now() >= deadline { reached_limit = true; break; }
                let path = entry.path();
                let Ok(ft) = entry.file_type() else { continue; };
                if ft.is_symlink() { continue; }
                if ft.is_dir() {
                    let name = path.file_name().and_then(|v| v.to_str()).unwrap_or_default().to_lowercase();
                    if !SKIP.contains(&name.as_str()) { stack.push(path); }
                    continue;
                }
                if !ft.is_file() { continue; }
                let name = path.file_name().and_then(|v| v.to_str()).unwrap_or_default().to_string();
                let lower = name.to_lowercase();
                if lower == "config.json" { has_config = true; }
                if lower.ends_with(".safetensors") || lower.ends_with(".bin") || lower.ends_with(".gguf") { has_weights = true; }
                let extension = path.extension().and_then(|v| v.to_str()).unwrap_or_default().to_lowercase();
                let dataset_named = ["dataset", "train", "training", "data", "records", "examples", "conversation", "chat"]
                    .iter().any(|token| lower.contains(token));
                if extension == "jsonl" || (extension == "json" && dataset_named) {
                    files.push(path);
                }
            }
            if has_config && has_weights && items.len() < MAX_ITEMS {
                items.push(TrainingDiscoveryItem { path: dir.to_string_lossy().to_string(), name: dir.file_name().and_then(|v| v.to_str()).unwrap_or("Model folder").to_string(), kind: "model".into(), details: "Model configuration and weight files detected; compatibility still needs inspection.".into() });
            }
            for path in files {
                if items.len() >= MAX_ITEMS { reached_limit = true; break; }
                items.push(TrainingDiscoveryItem { name: path.file_name().and_then(|v| v.to_str()).unwrap_or("Dataset").to_string(), path: path.to_string_lossy().to_string(), kind: "dataset".into(), details: "Potential JSON/JSONL dataset; records and schema have not yet been validated.".into() });
            }
            if reached_limit || items.len() >= MAX_ITEMS { reached_limit = true; break; }
        }
        items.sort_by(|a, b| a.kind.cmp(&b.kind).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())));
        TrainingDiscoveryResult { root: root.to_string_lossy().to_string(), items, scanned_directories: scanned, reached_limit }
    }).await.map_err(|e| format!("Training resource discovery failed: {e}"))
}

#[tauri::command]
async fn inspect_training_pipeline(
    app: AppHandle,
    state: State<'_, AppState>,
    pipeline_path: String,
    training_python: String,
    base_model: String,
    dataset_path: String,
) -> Result<Value, String> {
    let request_id = Uuid::new_v4().simple().to_string();
    let config = state.config.read().await.clone();
    let workspace = tasks::resolve_workspace(&app, &config.workspace_dir)
        .map_err(|error| error::command_error_with_detail(AppErrorCode::ReadFailed, &error))?;
    let python = if config.python_executable.trim().is_empty() { "python" } else { config.python_executable.trim() };
    let (program, prefix_args) = tasks::worker_command_parts(&app, python)
        .map_err(|error| error::command_error_with_detail(AppErrorCode::ProcessFailed, &error))?;
    let mut command = Command::new(program);
    command.args(prefix_args).arg("inspect-pipeline");
    // An empty script path selects the built-in Native Trainer. Do not pass an
    // empty --pipeline value across Windows native-process argument parsing.
    if !pipeline_path.trim().is_empty() {
        command.arg("--pipeline").arg(pipeline_path.trim());
    }
    command
        .arg("--training-python").arg(training_python.trim())
        .arg("--base-model").arg(base_model.trim())
        .arg("--dataset-path").arg(dataset_path.trim())
        .arg("--workspace").arg(workspace.to_string_lossy().to_string())
        .env("ASKOZERO_REQUEST_ID", &request_id)
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let child = command.spawn().map_err(|error| {
        error::command_error_with_detail(AppErrorCode::ProcessFailed, &format!("Could not start Worker for compatibility inspection: {error}"))
    })?;
    let process_result = tokio::time::timeout(
        Duration::from_secs(30),
        wait_for_bounded_process_output(child, MAX_PIPELINE_INSPECT_STDOUT_BYTES, MAX_PIPELINE_INSPECT_STDERR_BYTES),
    ).await
        .map_err(|_| error::command_error_with_detail(AppErrorCode::Timeout, "Worker compatibility inspection exceeded 30 seconds; the process was stopped."))?
        .map_err(|error| {
            let code = AppErrorCode::classify_message(&error);
            error::command_error_with_detail(if code == AppErrorCode::Unknown { AppErrorCode::ProcessFailed } else { code }, &error)
        })?;
    let (status, stdout_bytes, stdout_exceeded, stderr_bytes, stderr_exceeded) = process_result;
    if stdout_exceeded {
        return Err(error::command_error_with_detail(AppErrorCode::ResourceExhausted, "Worker compatibility output exceeded the 2 MiB safety limit."));
    }
    if !status.success() {
        if let Some((code, detail)) = worker_error_details_from_output(&stdout_bytes, &request_id) {
            return Err(error::command_error_with_detail(code, &detail));
        }
        let mut diagnostic = String::from_utf8_lossy(&stderr_bytes).trim().to_string();
        if diagnostic.is_empty() { diagnostic = String::from_utf8_lossy(&stdout_bytes).trim().to_string(); }
        if stderr_exceeded { diagnostic.push_str("\n[stderr truncated after 256 KiB]"); }
        if diagnostic.is_empty() { diagnostic = format!("Worker exited with code {:?} without a diagnostic message.", status.code()); }
        let code = AppErrorCode::classify_message(&diagnostic);
        return Err(error::command_error_with_detail(if code == AppErrorCode::Unknown { AppErrorCode::ProcessFailed } else { code }, &diagnostic));
    }
    let raw = String::from_utf8_lossy(&stdout_bytes);
    for line in raw.lines().rev() {
        let Ok(value) = serde_json::from_str::<Value>(line) else { continue; };
        if value.get("type").and_then(Value::as_str) != Some("capabilities") { continue; }
        if !worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
            return Err(error::command_error_with_detail(
                AppErrorCode::Unsupported,
                "Worker protocol mismatch: expected askozero.worker version 1 and a matching request ID. Rebuild the application and its bundled Worker together.",
            ));
        }
        let valid_strings = |key: &str| value.get(key).and_then(Value::as_array)
            .is_some_and(|items| items.iter().all(Value::is_string));
        let engine = value.get("engine");
        let common_valid = value.get("qlora").and_then(Value::as_bool).is_some()
            && value.get("resume").and_then(Value::as_bool).is_some()
            && valid_strings("flags")
            && valid_strings("methodChoices")
            && valid_strings("optimizerChoices")
            && engine.is_some_and(Value::is_object);
        let native_valid = if pipeline_path.trim().is_empty() {
            engine.and_then(|item| item.get("kind")).and_then(Value::as_str) == Some("native")
                && engine.and_then(|item| item.get("name")).and_then(Value::as_str) == Some("ASKOZERO Native Trainer")
                && engine.and_then(|item| item.get("trainerAvailable")).and_then(Value::as_bool).is_some()
                && engine.and_then(|item| item.get("ready")).and_then(Value::as_bool).is_some()
                && engine.and_then(|item| item.get("model")).is_some_and(Value::is_object)
                && engine.and_then(|item| item.get("dataset")).is_some_and(Value::is_object)
                && engine.and_then(|item| item.get("environment")).is_some_and(Value::is_object)
        } else {
            true
        };
        return if common_valid && native_valid {
            Ok(value)
        } else {
            Err(error::command_error_with_detail(
                AppErrorCode::CorruptData,
                "Worker returned a capabilities record that does not match the Native Trainer inspection contract.",
            ))
        };
    }
    if let Some((code, detail)) = worker_error_details_from_output(&stdout_bytes, &request_id) {
        return Err(error::command_error_with_detail(code, &detail));
    }
    let mut diagnostic = String::from_utf8_lossy(&stderr_bytes).trim().to_string();
    if diagnostic.is_empty() { diagnostic = "Worker exited successfully but did not return a capabilities record.".into(); }
    Err(error::command_error_with_detail(AppErrorCode::ProcessFailed, &diagnostic))
}

#[cfg(test)]
mod training_pipeline_error_contract_tests {
    use super::error::AppErrorCode;
    use super::worker_error_code_from_output;

    #[test]
    fn worker_error_code_prefers_a_known_explicit_code() {
        let output = br#"{"type":"error","errorCode":"invalid_input","message":"unclassified detail"}"#;
        assert_eq!(worker_error_code_from_output(output), Some(AppErrorCode::InvalidInput));
    }

    #[test]
    fn worker_unknown_code_falls_back_to_message_classification() {
        let output = br#"{"type":"error","errorCode":"unknown","message":"CUDA out of memory"}"#;
        assert_eq!(worker_error_code_from_output(output), Some(AppErrorCode::ResourceExhausted));
    }

    #[test]
    fn non_error_worker_records_do_not_become_errors() {
        let output = br#"{"type":"capabilities","flags":[]}"#;
        assert_eq!(worker_error_code_from_output(output), None);
    }
}

#[cfg(test)]
mod bounded_output_file_tests {
    use super::read_file_capped;
    use std::io::Write;
    use uuid::Uuid;

    #[tokio::test]
    async fn capped_file_reader_accepts_exact_limit_and_rejects_larger_files() {
        let root = std::env::temp_dir().join(format!("askozero-output-cap-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("output.bin");
        {
            let mut file = std::fs::File::create(&path).unwrap();
            file.write_all(b"12345678").unwrap();
        }
        assert_eq!(read_file_capped(&path, 8, "test output").await.unwrap(), b"12345678");
        {
            let mut file = std::fs::File::create(&path).unwrap();
            file.write_all(b"123456789").unwrap();
        }
        assert!(read_file_capped(&path, 8, "test output").await.is_err());
        std::fs::remove_dir_all(root).unwrap();
    }
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct HardwareGpuInfo {
    name: String,
    driver_version: Option<String>,
    /// DXGI IDXGIAdapter1::GetDesc1 DedicatedVideoMemory (64-bit), when matched.
    dedicated_video_memory_mb: Option<u64>,
    memory_source: Option<String>,
    /// Legacy WMI AdapterRAM, retained for diagnostics only (32-bit and capped).
    reported_adapter_ram_mb: Option<u64>,
    /// Per-adapter DXGI matching/enumeration details for field diagnostics.
    dxgi_diagnostic: Option<String>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct HardwareDiskInfo {
    name: String,
    filesystem: Option<String>,
    total_mb: u64,
    free_mb: u64,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct HardwareInventory {
    os_name: String,
    os_version: String,
    os_architecture: String,
    cpu_name: String,
    cpu_manufacturer: String,
    cpu_architecture: String,
    physical_cores: Option<u32>,
    logical_cores: Option<u32>,
    ram_total_mb: u64,
    ram_available_mb: u64,
    gpus: Vec<HardwareGpuInfo>,
    disks: Vec<HardwareDiskInfo>,
    detected_tools: Vec<String>,
    source: String,
    warnings: Vec<String>,
    warning_codes: Vec<String>,
}

#[tauri::command]
async fn get_hardware_inventory() -> Result<HardwareInventory, String> {
    protect_native_command(get_hardware_inventory_inner()).await
}

async fn get_hardware_inventory_inner() -> Result<HardwareInventory, String> {
    #[cfg(windows)]
    {
        // Use Windows CIM for CPU/OS/disk metadata and native DXGI for adapter
        // identities and 64-bit dedicated VRAM. No vendor utility, PowerShell
        // Add-Type, CodeDom compiler, TEMP/TMP path, or compute-backend choice is involved.
        let script = r#"
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$warnings = New-Object System.Collections.Generic.List[string]
$warningCodes = New-Object System.Collections.Generic.List[string]

$cpu = @()
try { $cpu = @(Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop) }
catch { $warnings.Add(('CPU inventory unavailable: ' + $_.Exception.Message)); $warningCodes.Add('cpu_inventory_unavailable') }

$os = $null
try { $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop }
catch { $warnings.Add(('Operating-system CIM inventory unavailable: ' + $_.Exception.Message)); $warningCodes.Add('os_inventory_unavailable') }

$computer = $null
try { $computer = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop }
catch { $warnings.Add(('System memory CIM inventory unavailable: ' + $_.Exception.Message)); $warningCodes.Add('memory_inventory_unavailable') }

# DXGI enumeration is performed natively in Rust before PowerShell starts.
# This avoids Add-Type/CodeDom compilation and therefore has no dependency on
# TEMP/TMP, a C# compiler, or PowerShell's temporary-file implementation.
$dxgiAdapters = @()
$dxgiFailure = [Environment]::GetEnvironmentVariable('ASKOZERO_DXGI_FAILURE', 'Process')
try {
  $dxgiJson = [Environment]::GetEnvironmentVariable('ASKOZERO_DXGI_ADAPTERS', 'Process')
  if (-not [string]::IsNullOrWhiteSpace($dxgiJson)) {
    $parsedDxgi = ConvertFrom-Json -InputObject $dxgiJson -ErrorAction Stop
    $dxgiAdapters = @($parsedDxgi)
  }
} catch {
  $dxgiFailure = 'Native DXGI result could not be decoded: ' + $_.Exception.Message
}
if ($dxgiFailure) {
  $warnings.Add(('DXGI adapter memory inventory unavailable: ' + $dxgiFailure))
  $warningCodes.Add('dxgi_vram_unavailable')
}

$dxgiCandidateSummary = @($dxgiAdapters | ForEach-Object {
  ('{0} [API={1}, Vendor=0x{2:X4}, Device=0x{3:X4}, Dedicated={4} MB]' -f [string]$_.Name, [string]$_.EnumerationApi, [uint32]$_.VendorId, [uint32]$_.DeviceId, [uint64]$_.DedicatedVideoMemoryMb)
}) -join '; '
# Win32_VideoController.AdapterRAM is a 32-bit WMI field; keep it diagnostic only.
# Confirmed VRAM comes only from native DXGI DedicatedVideoMemory after a unique PCI match.
$gpu = @()
try {
  $wmiAdapters = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop)
  foreach ($adapter in $wmiAdapters) {
    $ram = $null
    if ($adapter.AdapterRAM -and [double]$adapter.AdapterRAM -gt 0) { $ram = [int64][math]::Round(([double]$adapter.AdapterRAM / 1MB)) }
    $wmiKey = ([string]$adapter.Name -replace '[^a-zA-Z0-9]', '').ToLowerInvariant()
    $pnpId = [string]$adapter.PNPDeviceID
    $vendorMatch = [regex]::Match($pnpId, 'VEN_([0-9A-F]{4})', [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    $deviceMatch = [regex]::Match($pnpId, 'DEV_([0-9A-F]{4})', [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    $matches = @()
    $matchMode = 'none'
    if ($vendorMatch.Success -and $deviceMatch.Success) {
      $wmiVendorId = [Convert]::ToUInt32($vendorMatch.Groups[1].Value, 16)
      $wmiDeviceId = [Convert]::ToUInt32($deviceMatch.Groups[1].Value, 16)
      $pciMatches = @($dxgiAdapters | Where-Object { [uint32]$_.VendorId -eq $wmiVendorId -and [uint32]$_.DeviceId -eq $wmiDeviceId })
      if ($pciMatches.Count -eq 1) { $matches = $pciMatches; $matchMode = 'PCI vendor/device' }
      elseif ($pciMatches.Count -gt 1) {
        $matches = @($pciMatches | Where-Object {
          $dxgiKey = ([string]$_.Name -replace '[^a-zA-Z0-9]', '').ToLowerInvariant()
          $dxgiKey -and $wmiKey -and ($dxgiKey -eq $wmiKey -or ($dxgiKey.Length -ge 5 -and $wmiKey.Length -ge 5 -and ($dxgiKey.Contains($wmiKey) -or $wmiKey.Contains($dxgiKey))))
        })
        if ($matches.Count -eq 1) { $matchMode = 'PCI + name' }
      }
    }
    if ($matches.Count -ne 1) {
      $nameMatches = @($dxgiAdapters | Where-Object {
        $dxgiKey = ([string]$_.Name -replace '[^a-zA-Z0-9]', '').ToLowerInvariant()
        $dxgiKey -and $wmiKey -and ($dxgiKey -eq $wmiKey -or ($dxgiKey.Length -ge 5 -and $wmiKey.Length -ge 5 -and ($dxgiKey.Contains($wmiKey) -or $wmiKey.Contains($dxgiKey))))
      })
      if ($nameMatches.Count -eq 1) { $matches = $nameMatches; $matchMode = 'normalized adapter name' }
    }
    # A sole WMI and sole DXGI adapter may be paired when names differ by driver branding.
    if ($matches.Count -ne 1 -and $wmiAdapters.Count -eq 1 -and $dxgiAdapters.Count -eq 1) { $matches = @($dxgiAdapters[0]); $matchMode = 'single-adapter fallback' }
    $dedicatedMb = $null
    if ($matches.Count -eq 1 -and [uint64]$matches[0].DedicatedVideoMemoryMb -gt 0) { $dedicatedMb = [uint64]$matches[0].DedicatedVideoMemoryMb }
    $memorySource = if ($dedicatedMb) { 'DXGI' } else { $null }
    if ($matches.Count -eq 1) {
      $dxgiDiagnostic = ('Matched by {0}: {1}; API={2}; DedicatedVideoMemory={3} MB; Vendor=0x{4:X4}; Device=0x{5:X4}' -f $matchMode, [string]$matches[0].Name, [string]$matches[0].EnumerationApi, [uint64]$matches[0].DedicatedVideoMemoryMb, [uint32]$matches[0].VendorId, [uint32]$matches[0].DeviceId)
    } elseif ($dxgiFailure) {
      $dxgiDiagnostic = ('Native DXGI enumeration failed. Error: {0}' -f $dxgiFailure)
    } elseif ($dxgiAdapters.Count -eq 0) {
      $dxgiDiagnostic = 'Native DXGI 1.1 and DXGI 1.0 enumeration returned no adapters.'
    } else {
      $dxgiDiagnostic = ('No unique DXGI match for WMI adapter "{0}". DXGI candidates: {1}' -f [string]$adapter.Name, $dxgiCandidateSummary)
    }
    $gpu += [pscustomobject]@{
      name = [string]$adapter.Name
      driverVersion = [string]$adapter.DriverVersion
      dedicatedVideoMemoryMb = $dedicatedMb
      memorySource = $memorySource
      reportedAdapterRamMb = $ram
      dxgiDiagnostic = $dxgiDiagnostic
    }
  }
} catch { $warnings.Add(('Video-adapter CIM inventory unavailable: ' + $_.Exception.Message)); $warningCodes.Add('gpu_inventory_unavailable') }

$disks = @()
try {
  $disks = @(Get-CimInstance -ClassName Win32_LogicalDisk -Filter 'DriveType=3' -ErrorAction Stop | ForEach-Object {
    [pscustomobject]@{
      name = [string]$_.DeviceID
      filesystem = [string]$_.FileSystem
      totalMb = if ($_.Size) { [int64][math]::Round(([double]$_.Size / 1MB)) } else { 0 }
      freeMb = if ($_.FreeSpace) { [int64][math]::Round(([double]$_.FreeSpace / 1MB)) } else { 0 }
    }
  })
} catch { $warnings.Add(('Local-drive CIM inventory unavailable: ' + $_.Exception.Message)); $warningCodes.Add('disk_inventory_unavailable') }

$cpuArchCodes = @($cpu | Select-Object -ExpandProperty Architecture -Unique)
$cpuArch = foreach ($code in $cpuArchCodes) {
  switch ([int]$code) { 0 {'x86'} 5 {'ARM'} 9 {'x64'} 12 {'ARM64'} default {"Unknown ($code)"} }
}
$physicalCores = $null
$logicalCores = $null
if ($cpu.Count -gt 0) {
  $physicalValue = ($cpu | Measure-Object -Property NumberOfCores -Sum).Sum
  $logicalValue = ($cpu | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
  if ($null -ne $physicalValue) { $physicalCores = [int]$physicalValue }
  if ($null -ne $logicalValue) { $logicalCores = [int]$logicalValue }
}
$ramTotalMb = 0
$ramAvailableMb = 0
if ($os) {
  if ($os.TotalVisibleMemorySize) { $ramTotalMb = [int64][math]::Round(([double]$os.TotalVisibleMemorySize / 1024)) }
  if ($os.FreePhysicalMemory) { $ramAvailableMb = [int64][math]::Round(([double]$os.FreePhysicalMemory / 1024)) }
}
if ($ramTotalMb -le 0 -and $computer -and $computer.TotalPhysicalMemory) {
  $ramTotalMb = [int64][math]::Round(([double]$computer.TotalPhysicalMemory / 1MB))
}
if ($ramAvailableMb -le 0) {
  $warnings.Add('Available physical memory was not reported by Windows CIM.')
  $warningCodes.Add('available_memory_unavailable')
}
if ($cpu.Count -eq 0) {
  $warnings.Add('Windows CIM did not return processor information; environment fallback is shown where available.')
  if (-not $warningCodes.Contains('cpu_inventory_unavailable')) { $warningCodes.Add('cpu_inventory_unavailable') }
}
if ($ramTotalMb -le 0) {
  $warnings.Add('Windows CIM did not return total physical memory.')
  if (-not $warningCodes.Contains('memory_inventory_unavailable')) { $warningCodes.Add('memory_inventory_unavailable') }
}
$tools = @('ffmpeg','python') | Where-Object { Get-Command $_ -ErrorAction SilentlyContinue } | ForEach-Object { [string]$_ }
$result = [pscustomobject]@{
  osName = if ($os) { [string]$os.Caption } else { [string]$env:OS }
  osVersion = if ($os) { [string]$os.Version } else { [string][Environment]::OSVersion.Version }
  osArchitecture = if ($os) { [string]$os.OSArchitecture } else { [string]$env:PROCESSOR_ARCHITECTURE }
  cpuName = if ($cpu.Count -gt 0) { (($cpu | Select-Object -ExpandProperty Name -Unique) -join ' + ') } else { [string]$env:PROCESSOR_IDENTIFIER }
  cpuManufacturer = if ($cpu.Count -gt 0) { (($cpu | Select-Object -ExpandProperty Manufacturer -Unique) -join ' + ') } else { '' }
  cpuArchitecture = if (@($cpuArch).Count -gt 0) { (@($cpuArch | Select-Object -Unique) -join ' + ') } else { [string]$env:PROCESSOR_ARCHITECTURE }
  physicalCores = $physicalCores
  logicalCores = $logicalCores
  ramTotalMb = $ramTotalMb
  ramAvailableMb = $ramAvailableMb
  gpus = @($gpu)
  disks = @($disks)
  detectedTools = @($tools)
  warnings = @($warnings.ToArray())
  warningCodes = @($warningCodes.ToArray() | Select-Object -Unique)
}
$result | ConvertTo-Json -Compress -Depth 6
"#;
        let (dxgi_adapters, dxgi_failure) = match tokio::time::timeout(
            Duration::from_secs(5),
            tokio::task::spawn_blocking(native_dxgi::enumerate),
        ).await {
            Ok(Ok(Ok(adapters))) => (adapters, None),
            Ok(Ok(Err(error))) => (Vec::new(), Some(error)),
            Ok(Err(error)) => (Vec::new(), Some(format!("Native DXGI worker failed: {error}"))),
            Err(_) => (Vec::new(), Some("Native DXGI enumeration exceeded the 5-second safety timeout".to_string())),
        };
        let dxgi_adapters_json = serde_json::to_string(&dxgi_adapters)
            .unwrap_or_else(|_| "[]".to_string());

        let mut inventory_command = Command::new("powershell.exe");
        inventory_command
            .args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true)
            .env("ASKOZERO_DXGI_ADAPTERS", dxgi_adapters_json);
        if let Some(error) = dxgi_failure.as_deref() {
            inventory_command.env("ASKOZERO_DXGI_FAILURE", error);
        } else {
            inventory_command.env_remove("ASKOZERO_DXGI_FAILURE");
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x08000000;
            inventory_command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
        }
        let child = inventory_command.spawn().map_err(|e| format!("Не удалось запустить Windows CIM: {e}"))?;
        let output = tokio::time::timeout(
            Duration::from_secs(15),
            tasks::wait_for_process_output_capped(child, 1024 * 1024, 256 * 1024, "Windows CIM"),
        ).await.map_err(|_| "Определение оборудования превысило 15 секунд".to_string())??;
        if output.stdout_exceeded {
            return Err("Windows CIM вернул слишком большой объём данных об оборудовании (лимит 1 МиБ).".into());
        }
        if !output.status.success() {
            let stderr = String::from_utf8_lossy(&output.stderr);
            let truncated = if output.stderr_exceeded { " [stderr truncated after 256 KiB]" } else { "" };
            return Err(format!("Windows CIM завершился с ошибкой: {}{}", stderr.trim(), truncated));
        }
        let stdout = String::from_utf8_lossy(&output.stdout);
        let value: Value = serde_json::from_str(stdout.trim()).map_err(|e| format!("Не удалось разобрать сведения Windows CIM: {e}; ответ: {}", stdout.chars().take(500).collect::<String>()))?;
        let string = |key: &str| value.get(key).and_then(Value::as_str).unwrap_or_default().to_string();
        let number = |key: &str| value.get(key).and_then(Value::as_u64);
        let gpu_values: Vec<Value> = match value.get("gpus") {
            Some(Value::Array(items)) => items.clone(),
            Some(Value::Object(_)) => vec![value["gpus"].clone()],
            _ => Vec::new(),
        };
        let gpus = gpu_values.into_iter().filter_map(|item| {
            let name = item.get("name").and_then(Value::as_str).unwrap_or_default().trim().to_string();
            if name.is_empty() { return None; }
            Some(HardwareGpuInfo {
                name,
                driver_version: item.get("driverVersion").and_then(Value::as_str).filter(|v| !v.trim().is_empty()).map(str::to_string),
                dedicated_video_memory_mb: item.get("dedicatedVideoMemoryMb").and_then(Value::as_u64),
                memory_source: item.get("memorySource").and_then(Value::as_str).map(str::to_string),
                reported_adapter_ram_mb: item.get("reportedAdapterRamMb").and_then(Value::as_u64),
                dxgi_diagnostic: item.get("dxgiDiagnostic").and_then(Value::as_str).map(str::to_string),
            })
        }).collect::<Vec<_>>();
        let disk_values: Vec<Value> = match value.get("disks") {
            Some(Value::Array(items)) => items.clone(),
            Some(Value::Object(_)) => vec![value["disks"].clone()],
            _ => Vec::new(),
        };
        let disks = disk_values.into_iter().filter_map(|item| {
            let name = item.get("name").and_then(Value::as_str).unwrap_or_default().trim().to_string();
            if name.is_empty() { return None; }
            Some(HardwareDiskInfo {
                name,
                filesystem: item.get("filesystem").and_then(Value::as_str).filter(|v| !v.trim().is_empty()).map(str::to_string),
                total_mb: item.get("totalMb").and_then(Value::as_u64).unwrap_or(0),
                free_mb: item.get("freeMb").and_then(Value::as_u64).unwrap_or(0),
            })
        }).collect::<Vec<_>>();
        let mut warnings = value.get("warnings").and_then(Value::as_array)
            .map(|items| items.iter().filter_map(Value::as_str).map(str::to_string).collect::<Vec<_>>())
            .unwrap_or_default();
        let mut warning_codes = value.get("warningCodes").and_then(Value::as_array)
            .map(|items| items.iter().filter_map(Value::as_str).map(str::to_string).collect::<Vec<_>>())
            .unwrap_or_default();
        if !gpus.is_empty() && gpus.iter().any(|gpu| gpu.dedicated_video_memory_mb.is_none()) {
            if !warning_codes.iter().any(|code| code == "dxgi_vram_unavailable") {
                warning_codes.push("vram_capacity_unconfirmed".to_string());
            }
            warnings.push("Для одного или нескольких адаптеров Windows не вернула подтверждённую ёмкость VRAM через DXGI. Ограниченное поле WMI AdapterRAM сохранено только для диагностики и не используется как подтверждённый объём памяти.".to_string());
        }
        if gpus.is_empty() {
            warning_codes.push("no_video_adapters_returned".to_string());
            warnings.push("Windows CIM не вернул видеоустройства. Проверьте драйверы и разрешения системной службы.".to_string());
        }
        Ok(HardwareInventory {
            os_name: string("osName"),
            os_version: string("osVersion"),
            os_architecture: string("osArchitecture"),
            cpu_name: string("cpuName"),
            cpu_manufacturer: string("cpuManufacturer"),
            cpu_architecture: string("cpuArchitecture"),
            physical_cores: number("physicalCores").and_then(|v| u32::try_from(v).ok()),
            logical_cores: number("logicalCores").and_then(|v| u32::try_from(v).ok()),
            ram_total_mb: number("ramTotalMb").unwrap_or(0),
            ram_available_mb: number("ramAvailableMb").unwrap_or(0),
            gpus,
            disks,
            detected_tools: value.get("detectedTools").and_then(Value::as_array).map(|items| items.iter().filter_map(Value::as_str).map(str::to_string).collect()).unwrap_or_default(),
            source: "Native DXGI + Windows CIM / Win32_* inventory".into(),
            warnings,
            warning_codes,
        })
    }
    #[cfg(not(windows))]
    {
        Err("Автоматическая инвентаризация оборудования в этой сборке реализована только для Windows. На этой платформе ASKOZERO не выбирает GPU или вычислительный backend автоматически.".into())
    }
}

#[tauri::command]
async fn verify_model_generation(
    app: AppHandle,
    state: State<'_, AppState>,
    profile_id: String,
) -> Result<Value, String> {
    let result = protect_native_command(async {
        let config = state.config.read().await.clone();
        let mut profile = model_hub::find_profile(&config.profiles, &profile_id)
            .map_err(|_| command_error(AppErrorCode::NotFound))?.clone();
        // User-triggered test generations also participate in the coordinator.
        let needs_local_gpu = tasks::profile_uses_local_gpu(&profile);
        let _gpu_guard = if needs_local_gpu {
            Some(state.gpu_runtime_gate.clone().lock_owned().await)
        } else { None };
        if needs_local_gpu {
            tasks::suspend_managed_audio_server_for_gpu_task(&app, &state).await?;
        }
        tasks::record_event(
            &app, &state, "runtime", "info", "generation_check_profile_loaded",
            format!("Проверка endpoint начата для профиля «{}»; идентификатор модели: {}.",
                profile.name, if profile.model.trim().is_empty() { "не выбран" } else { "задан" }),
        ).await;
        tasks::ensure_profile_server(&app, &state, &profile).await
            .map_err(|error| error::command_error_with_detail(AppErrorCode::classify_message(&error), &error))?;
        tasks::record_event(&app, &state, "runtime", "info", "generation_check_endpoint_ready",
            "Endpoint доступен; проверяется каталог и выбранный идентификатор модели.").await;
        if profile.model.trim().is_empty() {
            let catalog = model_hub::discover_models_with_timeout(
                &profile, std::time::Duration::from_secs(3), std::time::Duration::from_secs(8),
            ).await.map_err(|error| error::command_error_with_detail(AppErrorCode::classify_message(&error), &error))?;
            match catalog.as_slice() {
                [only] => profile.model = only.id.clone(),
                [] => return Err(error::command_error_with_detail(AppErrorCode::NotFound, "The endpoint returned an empty model catalogue. Select or load a model in the server first.")),
                _ => return Err(error::command_error_with_detail(AppErrorCode::InvalidInput, "The endpoint returned more than one model. Select the intended model in Model Hub before testing generation.")),
            }
        }
        tasks::record_event(&app, &state, "runtime", "info", "generation_check_request_started",
            "Отправлен короткий тестовый запрос генерации; ответ не сохраняется в истории чата.").await;
        let response = chat::verify_profile_generation(&profile).await
            .map_err(|error| error::command_error_with_detail(AppErrorCode::classify_message(&error), &error))?;
        tasks::record_event(&app, &state, "runtime", "success", "generation_check_request_completed",
            "Endpoint вернул текстовый ответ тестовой генерации.").await;
        Ok(response)
    }).await;

    match result {
        Ok(value) => {
            let duration = value.get("durationMs").and_then(Value::as_u64).unwrap_or_default();
            let chars = value.get("responseChars").and_then(Value::as_u64).unwrap_or_default();
            tasks::record_event(
                &app, &state, "runtime", "success", "generation_verified",
                format!("Тестовая генерация профиля подтверждена ({} мс, {} символов). Ответ теста не сохранялся в историю чата.", duration, chars),
            ).await;
            Ok(value)
        }
        Err(error) => {
            tasks::record_event(
                &app, &state, "runtime", "error", "generation_failed",
                format!("Тестовая генерация профиля не подтверждена: {}", qa_core::sanitize_diagnostic_message(&error)),
            ).await;
            Err(error)
        }
    }
}

fn normalize_optional_moe_value(value: Option<u32>) -> u32 {
    value.unwrap_or_default()
}

#[cfg(test)]
mod assess_local_model_argument_tests {
    use super::normalize_optional_moe_value;

    #[test]
    fn omitted_moe_settings_default_to_zero() {
        assert_eq!(normalize_optional_moe_value(None), 0);
    }

    #[test]
    fn configured_moe_settings_are_preserved() {
        assert_eq!(normalize_optional_moe_value(Some(512)), 512);
    }
}

#[tauri::command]
async fn assess_local_model(
    app: AppHandle,
    state: State<'_, AppState>,
    model_path: String,
    context_length: u32,
    threads: u32,
    threads_batch: u32,
    batch_size: u32,
    ubatch_size: u32,
    engine: String,
    flash_attention: String,
    fit_mode: String,
    load_mode: String,
    kv_cache_type_k: String,
    kv_cache_type_v: String,
    gpu_layers: i32,
    compute_device: String,
    kv_offload: bool,
    cpu_moe: bool,
    // Optional for compatibility with older frontends and empty MoE controls.
    // Zero keeps both optional MoE tuning values disabled.
    cpu_moe_layers: Option<u32>,
    moe_cache_mib: Option<u32>,
) -> Result<Value, String> {
    Box::pin(async move {
        tasks::record_event(
            &app, &state, "runtime", "info", "launch_assessment_started",
            "Оценка конфигурации локальной модели начата. Путь и содержимое модели не копируются в журнал.",
        ).await;
        let result = protect_native_command(async {
            let config = state.config.read().await.clone();
            let configured_python = config.python_executable.trim();
            let manifest_root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).parent().unwrap_or(Path::new(".")).to_path_buf();
            let venv_python = if cfg!(windows) { manifest_root.join(".venv").join("Scripts").join("python.exe") } else { manifest_root.join(".venv").join("bin").join("python") };
            let python = if configured_python.is_empty() || configured_python.eq_ignore_ascii_case("python") || configured_python.eq_ignore_ascii_case("python3") {
                if venv_python.is_file() { venv_python.to_string_lossy().to_string() } else { "python".to_string() }
            } else { configured_python.to_string() };
            // The evaluator needs the same hardware inventory shown in Settings.
            // Keep this best-effort: if WMI is unavailable, RAM/CPU fallback telemetry
            // in the worker still runs and unknown GPU values remain explicitly unknown.
            let hardware_json = match get_hardware_inventory().await {
                Ok(inventory) => {
                    tasks::record_event(&app, &state, "runtime", "info", "launch_assessment_hardware_ready",
                        format!("Инвентаризация для оценки получена: CPU={}, GPU={}, RAM={} МиБ.",
                            !inventory.cpu_name.trim().is_empty(), inventory.gpus.len(), inventory.ram_total_mb)).await;
                    serde_json::to_string(&inventory).unwrap_or_else(|_| "{}".to_string())
                }
                Err(error) => {
                    tasks::record_event(&app, &state, "runtime", "warning", "launch_assessment_hardware_unavailable",
                        format!("Инвентаризация оборудования недоступна; оценка продолжена без неё: {}", qa_core::sanitize_diagnostic_message(&error))).await;
                    "{}".to_string()
                }
            };
            let request_id = Uuid::new_v4().simple().to_string();
            let (program, prefix_args) = tasks::worker_command_parts(&app, &python)?;
            let mut command = Command::new(program);
            command.args(prefix_args)
                .arg("evaluate-launch-config")
                .arg("--model-path").arg(model_path)
                .arg("--hardware-json").arg(hardware_json)
                .arg("--context-length").arg(context_length.to_string())
                .arg("--threads").arg(threads.to_string())
                .arg("--threads-batch").arg(threads_batch.to_string())
                .arg("--batch-size").arg(batch_size.to_string())
                .arg("--ubatch-size").arg(ubatch_size.to_string())
                .arg("--engine").arg(engine)
                .arg("--flash-attention").arg(flash_attention)
                .arg("--fit-mode").arg(fit_mode)
                .arg("--load-mode").arg(load_mode)
                .arg("--kv-cache-type-k").arg(kv_cache_type_k)
                .arg("--kv-cache-type-v").arg(kv_cache_type_v)
                .arg("--gpu-layers").arg(gpu_layers.to_string())
                .arg("--compute-device").arg(compute_device)
                .arg(if kv_offload { "--kv-offload" } else { "--no-kv-offload" })
                .arg(if cpu_moe { "--cpu-moe" } else { "--no-cpu-moe" })
                .arg("--cpu-moe-layers").arg(normalize_optional_moe_value(cpu_moe_layers).to_string())
                .arg("--moe-cache-mib").arg(normalize_optional_moe_value(moe_cache_mib).to_string())
                .env("ASKOZERO_REQUEST_ID", &request_id)
                .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true);
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                const CREATE_NO_WINDOW: u32 = 0x08000000;
                command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
            }
            let child = command.spawn().map_err(|error| {
                let code = AppErrorCode::classify_message(&error.to_string());
                let code = if code == AppErrorCode::Unknown { AppErrorCode::ProcessFailed } else { code };
                error::command_error_with_detail(code, &format!("Could not start launch evaluator: {error}"))
            })?;
            tasks::record_event(&app, &state, "runtime", "info", "launch_assessment_worker_started",
                "Процесс оценки конфигурации запущен.").await;
            let output = tokio::time::timeout(
                Duration::from_secs(60),
                tasks::wait_for_process_output_capped(child, 1024 * 1024, 256 * 1024, "model launch evaluator"),
            ).await.map_err(|_| error::command_error_with_detail(AppErrorCode::Timeout, "Launch evaluator exceeded the 60 second time limit; the worker was stopped."))?
                .map_err(|error| error::command_error_with_detail(AppErrorCode::ProcessFailed, &format!("Could not collect launch evaluator output: {error}")))?;
            tasks::record_event(&app, &state, "runtime", if output.status.success() { "info" } else { "warning" }, "launch_assessment_worker_exited",
                format!("Процесс оценки завершился: статус {:?}, stdout={} байт, stderr={} байт.", output.status.code(), output.stdout.len(), output.stderr.len())).await;
            if output.stdout_exceeded || output.stderr_exceeded {
                return Err(error::command_error_with_detail(AppErrorCode::ProcessFailed, "Launch evaluator output exceeded the configured 1 MiB stdout or 256 KiB stderr limit."));
            }
            let stdout = String::from_utf8_lossy(&output.stdout);
            if !output.status.success() {
                for line in stdout.lines().rev() {
                    if let Ok(value) = serde_json::from_str::<Value>(line) {
                        if value.get("type").and_then(Value::as_str) == Some("error") {
                            if !worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
                                return Err(error::command_error_with_detail(AppErrorCode::Unsupported, "Launch evaluator Worker protocol mismatch or request correlation failure."));
                            }
                            let message = value.get("message").and_then(Value::as_str).unwrap_or("Launch evaluator returned a structured error without a message.");
                            let code = value.get("errorCode")
                                .and_then(Value::as_str)
                                .and_then(AppErrorCode::from_str)
                                .or_else(|| Some(AppErrorCode::classify_message(message)))
                                .unwrap_or(AppErrorCode::Unknown);
                            return Err(error::command_error_with_detail(code, message));
                        }
                    }
                }
                let stderr = String::from_utf8_lossy(&output.stderr);
                let stdout_text = stdout.trim();
                let stderr_text = stderr.trim();
                let detail = match (stdout_text.is_empty(), stderr_text.is_empty()) {
                    (false, false) => format!("{stdout_text}\n{stderr_text}"),
                    (false, true) => stdout_text.to_string(),
                    (true, false) => stderr_text.to_string(),
                    (true, true) => "Worker завершился без диагностического сообщения.".to_string(),
                };
                let detail: String = detail.chars().take(1800).collect();
                let classified = AppErrorCode::classify_message(&detail);
                return Err(error::command_error_with_detail(
                    if classified == AppErrorCode::Unknown { AppErrorCode::ProcessFailed } else { classified },
                    &detail,
                ));
            }
            for line in stdout.lines().rev() {
                if let Ok(value) = serde_json::from_str::<Value>(line) {
                    match value.get("type").and_then(Value::as_str) {
                        Some("launch_config_evaluation") => {
                            if !worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
                                return Err(error::command_error_with_detail(AppErrorCode::Unsupported, "Launch evaluator Worker protocol mismatch or request correlation failure."));
                            }
                            return Ok(value);
                        }
                        Some("error") => {
                            if !worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
                                return Err(error::command_error_with_detail(AppErrorCode::Unsupported, "Launch evaluator Worker protocol mismatch or request correlation failure."));
                            }
                            let message = value.get("message").and_then(Value::as_str).unwrap_or("Launch evaluator returned a structured error without a message.");
                            let code = value.get("errorCode")
                                .and_then(Value::as_str)
                                .and_then(AppErrorCode::from_str)
                                .unwrap_or_else(|| AppErrorCode::classify_message(message));
                            return Err(error::command_error_with_detail(code, message));
                        }
                        _ => {}
                    }
                }
            }
            let stdout_text = stdout.trim();
            let stderr_text = String::from_utf8_lossy(&output.stderr).trim().to_string();
            let detail = match (stdout_text.is_empty(), stderr_text.is_empty()) {
                (false, false) => format!("Worker returned no launch_config_evaluation result. stdout: {stdout_text}; stderr: {stderr_text}"),
                (false, true) => format!("Worker returned no launch_config_evaluation result. stdout: {stdout_text}"),
                (true, false) => format!("Worker returned no launch_config_evaluation result. stderr: {stderr_text}"),
                (true, true) => "Worker exited without a launch_config_evaluation result or diagnostic output.".to_string(),
            };
            Err(error::command_error_with_detail(AppErrorCode::ProcessFailed, &detail))

        }).await;
        if result.is_err() {
            tasks::record_event(
                &app, &state, "runtime", "error", "launch_assessment_failed",
                format!("Оценка параметров запуска не завершилась: {}", result.as_ref().err().map(|message| qa_core::sanitize_diagnostic_message(message)).unwrap_or_else(|| "unknown evaluator failure".to_string())),
            ).await;
        } else {
            tasks::record_event(
                &app, &state, "runtime", "success", "launch_assessment_completed",
                "Оценка параметров запуска завершена.".to_string(),
            ).await;
        }
        result
    }).await
}
#[tauri::command]
async fn save_training_sample(
    app: AppHandle,
    state: State<'_, AppState>,
    kind: String,
    content: Option<String>,
    source_path: Option<String>,
) -> Result<String, String> {
    let config = state.config.read().await.clone();
    if config.training_data_directory.trim().is_empty() {
        return Err("Папка для обучающих материалов не выбрана".into());
    }
    let root = PathBuf::from(config.training_data_directory.trim());
    std::fs::create_dir_all(&root).map_err(|e| format!("Не удалось создать папку обучающих материалов: {e}"))?;
    let categories = ["Chat", "Images", "Video", "Audio", "Text", "Metadata"];
    for category in categories {
        std::fs::create_dir_all(root.join(category)).map_err(|e| format!("Не удалось создать подраздел {category}: {e}"))?;
    }
    let timestamp = chrono::Utc::now().to_rfc3339();
    let mut metadata = serde_json::json!({"timestamp": timestamp, "kind": kind});
    let saved_path = match kind.as_str() {
        "chat" => {
            if !config.training_data_collect_chat { return Err("Сбор текстовых диалогов выключен".into()); }
            let raw = content.ok_or_else(|| "Не переданы данные диалога".to_string())?;
            let parsed: Value = serde_json::from_str(&raw).map_err(|_| "Данные диалога имеют неверный формат".to_string())?;
            let entry = serde_json::json!({"timestamp": timestamp, "sample": parsed});
            use std::io::Write;
            let mut file = std::fs::OpenOptions::new().create(true).append(true).open(root.join("Chat").join("conversations.jsonl"))
                .map_err(|e| format!("Не удалось открыть журнал диалогов: {e}"))?;
            writeln!(file, "{}", serde_json::to_string(&entry).map_err(|e| e.to_string())?).map_err(|e| format!("Не удалось записать диалог: {e}"))?;
            "Chat/conversations.jsonl".to_string()
        }
        "image" | "video" | "audio" => {
            let permitted = match kind.as_str() {
                "image" => config.training_data_collect_images || config.training_data_collect_media,
                "video" => config.training_data_collect_video || config.training_data_collect_media,
                "audio" => config.training_data_collect_audio || config.training_data_collect_media,
                _ => false,
            };
            if !permitted { return Err(format!("Сбор материалов типа «{kind}» выключен")); }
            let source = PathBuf::from(source_path.ok_or_else(|| "Не указан исходный медиафайл".to_string())?);
            let source = source.canonicalize().map_err(|e| format!("Не удалось проверить исходный файл: {e}"))?;
            if !source.is_file() { return Err("Исходный медиафайл не является файлом".into()); }
            let workspace = tasks::resolve_workspace(&app, &config.workspace_dir)?;
            // Only generated media inside the workspace or explicitly configured
            // output folders may be copied into a training dataset. Do not grant
            // the entire AppData tree as an implicit source.
            let mut allowed_roots: Vec<PathBuf> = vec![workspace.clone()];
            for path in [&config.image.output_dir, &config.video.output_dir, &config.audio.output_dir] {
                if path.trim().is_empty() { continue; }
                let configured = PathBuf::from(path.trim());
                allowed_roots.push(if configured.is_absolute() { configured } else { workspace.join(configured) });
            }
            let is_allowed = allowed_roots.iter().filter_map(|path| path.canonicalize().ok()).any(|path| source.starts_with(path));
            if !is_allowed { return Err("Файл не находится в каталоге результатов ASKOZERO; автоматическое копирование запрещено".into()); }
            let folder = match kind.as_str() { "image" => "Images", "video" => "Video", _ => "Audio" };
            let original = source.file_name().and_then(|v| v.to_str()).unwrap_or("media.bin");
            let file_name = format!("{}_{}", Uuid::new_v4().simple(), original);
            let destination = root.join(folder).join(&file_name);
            std::fs::copy(&source, &destination).map_err(|e| format!("Не удалось скопировать медиафайл: {e}"))?;
            metadata["fileName"] = serde_json::Value::String(file_name);
            if let Some(raw_context) = content.as_deref() {
                if let Ok(context) = serde_json::from_str::<Value>(raw_context) {
                    metadata["context"] = context.clone();
                    let text_entry = serde_json::json!({"timestamp": timestamp, "kind": kind, "savedPath": format!("{folder}/{}", metadata["fileName"].as_str().unwrap_or("media")), "context": context});
                    use std::io::Write;
                    let mut text_file = std::fs::OpenOptions::new().create(true).append(true).open(root.join("Text").join("media_prompts.jsonl"))
                        .map_err(|e| format!("Не удалось открыть журнал параметров медиа: {e}"))?;
                    writeln!(text_file, "{}", serde_json::to_string(&text_entry).map_err(|e| e.to_string())?)
                        .map_err(|e| format!("Не удалось записать параметры медиа: {e}"))?;
                }
            }
            format!("{folder}/{}", metadata["fileName"].as_str().unwrap_or("media"))
        }
        _ => return Err("Неизвестный тип обучающего материала".into()),
    };
    metadata["savedPath"] = serde_json::Value::String(saved_path.clone());
    use std::io::Write;
    let mut index = std::fs::OpenOptions::new().create(true).append(true).open(root.join("Metadata").join("index.jsonl"))
        .map_err(|e| format!("Не удалось открыть индекс метаданных: {e}"))?;
    writeln!(index, "{}", serde_json::to_string(&metadata).map_err(|e| e.to_string())?)
        .map_err(|e| format!("Не удалось записать метаданные: {e}"))?;
    Ok(root.join(saved_path).to_string_lossy().to_string())
}

#[tauri::command]
async fn migrate_v04_data(app: AppHandle, state: State<'_, AppState>, legacy_workspace: String) -> Result<MigrationReport, String> {
    let config_save_guard = state.config_save_lock.clone().lock_owned().await;
    let source = PathBuf::from(legacy_workspace.trim());
    if !source.is_dir() { return Err("Выбранная папка не существует".into()); }
    let memory = if source.join("memory").is_dir() { source.join("memory") } else { source.clone() };
    let dest_root = app_data_dir(&app)?.join("migration").join("v0_4");
    let dest_memory = dest_root.join("memory");
    std::fs::create_dir_all(&dest_memory).map_err(|e| e.to_string())?;
    let allowed = ["studio_config.json", "chat_history.txt", "az_training_dataset.jsonl", "az_synthesis_dataset.jsonl", "experience_memory.json", "prompt_scorer.json", "pictures_index.json", "timing_history.json"];
    let mut copied = Vec::new();
    let mut warnings = Vec::new();
    let mut warning_details = Vec::new();
    let mut found_known_file = false;
    for name in allowed {
        let from = memory.join(name);
        if from.is_file() {
            found_known_file = true;
            let to = dest_memory.join(name);
            if !to.exists() {
                std::fs::copy(&from, &to).map_err(|e| format!("Не удалось перенести {name}: {e}"))?;
                copied.push(name.to_string());
            } else {
                warnings.push(format!("{} уже существует в папке миграции и не перезаписан", name));
                warning_details.push(MigrationWarning { code: "file_already_exists".into(), file_name: Some(name.to_string()) });
            }
        }
    }
    let legacy_cfg_path = dest_memory.join("studio_config.json");
    if legacy_cfg_path.is_file() {
        if let Ok(bytes) = qa_core::read_file_bounded(&legacy_cfg_path, qa_core::MAX_CONFIG_JSON_BYTES) {
            if let Ok(value) = serde_json::from_slice::<Value>(&bytes) {
                let mut config = state.config.read().await.clone();
                let provider = value.get("model_provider").and_then(Value::as_str).unwrap_or("llama_cpp").to_string();
                let url = value.get("model_url").and_then(Value::as_str).unwrap_or("http://127.0.0.1:9931").to_string();
                let model = value.get("model_name").and_then(Value::as_str).unwrap_or_default().to_string();
                let key_env = value.get("model_api_key_env").and_then(Value::as_str).unwrap_or_default().to_string();
                let profile_id = format!("migrated-{}", Uuid::new_v4().simple());
                let new_profile = ModelProfile {
                    id: profile_id.clone(), name: format!("Перенесено из v0.4 · {}", provider), provider_id: provider,
                    api_protocol: "auto".into(), base_url: url, model, server_path: String::new(), model_path: String::new(), context_length: 4096, gpu_layers: 0, compute_device: String::new(), api_key_env: key_env,
                    allow_insecure_http: false,
                    policy_note: value.get("model_policy_note").and_then(Value::as_str).unwrap_or_default().to_string(),
                    enabled_for_synthesis: false, enabled: true,
                    // Preserve forward compatibility when constructing profiles from
                    // the legacy v0.4 migration path: new llama.cpp runtime fields
                    // receive the same safe defaults as every other new profile.
                    ..ModelProfile::default()
                };
                config.profiles.push(new_profile);
                // Imported endpoints stay available but are not silently selected as the active model.
                if config.active_profile_id.is_empty() { config.active_profile_id.clear(); }
                let _ = profile_id;
                let config_file = config_path(&app)?;
                let config_to_persist = config.clone();
                let (write_result, config_save_guard) = tokio::task::spawn_blocking(move || {
                    let previous_is_valid = read_app_config_file(&config_file, qa_core::MAX_CONFIG_JSON_BYTES).is_ok();
                    let result = write_json_atomic(&config_file, &config_to_persist, qa_core::MAX_CONFIG_JSON_BYTES, previous_is_valid);
                    (result, config_save_guard)
                }).await.map_err(|_| command_error(AppErrorCode::WriteFailed))?;
                write_result?;
                *state.config.write().await = config;
                drop(config_save_guard);
            }
        }
    }
    if !found_known_file {
        warnings.push("В выбранной папке не найдены известные файлы памяти v0.4".into());
        warning_details.push(MigrationWarning { code: "no_known_files_found".into(), file_name: None });
    }
    Ok(MigrationReport { source_dir: source.to_string_lossy().to_string(), destination_dir: dest_memory.to_string_lossy().to_string(), copied_files: copied, warnings, warning_details })
}

#[tauri::command]
async fn read_image_preview(app: AppHandle, state: State<'_, AppState>, path: String) -> Result<String, String> {
    let config = state.config.read().await.clone();
    let workspace = tasks::resolve_workspace(&app, &config.workspace_dir)?;
    let configured_output = config.image.output_dir.trim();
    let output_root = if configured_output.is_empty() {
        if workspace.join("output").is_dir() && !workspace.join("Images").exists() { workspace.join("output") } else { workspace.join("Images") }
    } else {
        let path = PathBuf::from(configured_output);
        if path.is_absolute() { path } else { workspace.join(path) }
    };
    let root = output_root.canonicalize().map_err(|e| format!("Папка результатов недоступна: {e}"))?;
    let file = PathBuf::from(path.trim()).canonicalize().map_err(|e| format!("Изображение недоступно: {e}"))?;
    if !file.starts_with(&root) { return Err("Предпросмотр разрешён только для файлов в папке результатов ASKOZERO".into()); }
    let extension = file.extension().and_then(|v| v.to_str()).unwrap_or_default().to_ascii_lowercase();
    let mime = match extension.as_str() {
        "png" => "image/png", "jpg" | "jpeg" => "image/jpeg", "webp" => "image/webp", "bmp" => "image/bmp",
        _ => return Err("Формат изображения не поддерживается для предпросмотра".into()),
    };
    let metadata = std::fs::metadata(&file).map_err(|e| e.to_string())?;
    if !metadata.is_file() { return Err("Путь не указывает на файл изображения".into()); }
    const MAX_IMAGE_PREVIEW_BYTES: usize = 64 * 1024 * 1024;
    if metadata.len() > MAX_IMAGE_PREVIEW_BYTES as u64 {
        return Err(command_error(AppErrorCode::ResourceExhausted));
    }
    // The shared bounded reader also protects against a file growing after metadata inspection.
    let bytes = read_file_capped(&file, MAX_IMAGE_PREVIEW_BYTES, "предпросмотра изображения").await
        .map_err(|_| command_error(AppErrorCode::ResourceExhausted))?;
    use base64::Engine as _;
    Ok(format!("data:{};base64,{}", mime, base64::engine::general_purpose::STANDARD.encode(bytes)))
}

fn generated_media_roots(app: &AppHandle, workspace_dir: &str, media_kind: &str, config: &AppConfig) -> Result<Vec<PathBuf>, String> {
    let workspace = configured_workspace(app, workspace_dir)?;
    let (default_name, configured) = match media_kind {
        "image" => ("Images", config.image.output_dir.as_str()),
        "video" => ("Videos", config.video.output_dir.as_str()),
        "audio" => ("Audio", config.audio.output_dir.as_str()),
        _ => return Err("Неподдерживаемый тип медиафайла".into()),
    };
    let mut candidates = vec![workspace.join(default_name)];
    if !configured.trim().is_empty() {
        let path = PathBuf::from(configured.trim());
        candidates.push(if path.is_absolute() { path } else { workspace.join(path) });
    }
    let mut roots = Vec::new();
    for path in candidates {
        if let Ok(canonical) = path.canonicalize() {
            if canonical.is_dir() && !roots.contains(&canonical) { roots.push(canonical); }
        }
    }
    Ok(roots)
}

#[tauri::command]
async fn delete_generated_files(app: AppHandle, state: State<'_, AppState>, paths: Vec<String>, workspace_dir: String, media_kind: String) -> Result<usize, String> {
    if paths.is_empty() { return Ok(0); }
    let config = state.config.read().await.clone();
    let roots = generated_media_roots(&app, &workspace_dir, &media_kind, &config)?;
    if roots.is_empty() { return Err("Каталог результатов ещё не создан или не существует".into()); }
    let mut validated = Vec::with_capacity(paths.len());
    for value in paths {
        validated.push(protector::canonical_file_inside_roots(&value, &roots, "удаление результата")?);
    }
    for file in &validated {
        std::fs::remove_file(file).map_err(|e| format!("Не удалось удалить {}: {e}", file.display()))?;
    }
    Ok(validated.len())
}

#[tauri::command]
async fn copy_generated_files(app: AppHandle, state: State<'_, AppState>, paths: Vec<String>, destination_dir: String, workspace_dir: String, media_kind: String) -> Result<Vec<String>, String> {
    if paths.is_empty() { return Ok(Vec::new()); }
    let config = state.config.read().await.clone();
    let roots = generated_media_roots(&app, &workspace_dir, &media_kind, &config)?;
    if roots.is_empty() { return Err("Каталог результатов ещё не создан или не существует".into()); }
    let destination = PathBuf::from(destination_dir.trim()).canonicalize().map_err(|e| format!("Выберите существующую папку для сохранения: {e}"))?;
    if !destination.is_dir() { return Err("Папка назначения не существует".into()); }
    let mut copied = Vec::new();
    for value in paths {
        let source = protector::canonical_file_inside_roots(&value, &roots, "копирование результата")?;
        let name = source.file_name().ok_or_else(|| "Не удалось определить имя файла".to_string())?;
        let mut target = destination.join(name);
        let stem = source.file_stem().and_then(|v| v.to_str()).unwrap_or("result");
        let ext = source.extension().and_then(|v| v.to_str()).unwrap_or("");
        let mut index = 1u32;
        while target.exists() {
            let next_name = if ext.is_empty() { format!("{stem}_{index}") } else { format!("{stem}_{index}.{ext}") };
            target = destination.join(next_name);
            index += 1;
            if index > 10000 { return Err("Не удалось подобрать свободное имя файла".into()); }
        }
        std::fs::copy(&source, &target).map_err(|e| format!("Не удалось скопировать {}: {e}", source.display()))?;
        copied.push(target.to_string_lossy().to_string());
    }
    Ok(copied)
}

#[tauri::command]
async fn copy_to_dataset(app: AppHandle, state: State<'_, AppState>, source_path: String, dataset_dir: String, workspace_dir: String, media_kind: String) -> Result<String, String> {
    let config = state.config.read().await.clone();
    let roots = generated_media_roots(&app, &workspace_dir, &media_kind, &config)?;
    let source = protector::canonical_file_inside_roots(&source_path, &roots, "добавление результата в набор данных")?;
    let category = match media_kind.as_str() { "image" => "Images", "video" => "Videos", "audio" => "Audio", _ => return Err("Неподдерживаемый тип материала".into()) };
    let root = PathBuf::from(dataset_dir.trim()).canonicalize().map_err(|e| format!("Выберите существующую папку набора данных: {e}"))?;
    if !root.is_dir() { return Err("Путь набора данных должен быть папкой".into()); }
    let target_dir = root.join("Materials").join(category);
    std::fs::create_dir_all(&target_dir).map_err(|e| format!("Не удалось создать каталог материалов: {e}"))?;
    let file_name = source.file_name().ok_or_else(|| "Не удалось определить имя исходного файла".to_string())?;
    let mut target = target_dir.join(file_name);
    let stem = source.file_stem().and_then(|v| v.to_str()).unwrap_or("material");
    let ext = source.extension().and_then(|v| v.to_str()).unwrap_or("");
    let mut index = 1u32;
    while target.exists() {
        let name = if ext.is_empty() { format!("{stem}_{index}") } else { format!("{stem}_{index}.{ext}") };
        target = target_dir.join(name);
        index += 1;
        if index > 10000 { return Err("Не удалось подобрать свободное имя для копии".into()); }
    }
    std::fs::copy(&source, &target).map_err(|e| format!("Не удалось скопировать материал: {e}"))?;
    Ok(target.to_string_lossy().to_string())
}

#[tauri::command]
async fn open_in_file_manager(path: String) -> Result<(), String> {
    let target = PathBuf::from(path.trim());
    if !target.exists() { return Err("Путь не существует".into()); }
    #[cfg(target_os = "windows")]
    let mut command = { let mut c = std::process::Command::new("explorer.exe"); c.arg(target); c };
    #[cfg(target_os = "macos")]
    let mut command = { let mut c = std::process::Command::new("open"); c.arg(target); c };
    #[cfg(all(unix, not(target_os = "macos")))]
    let mut command = { let mut c = std::process::Command::new("xdg-open"); c.arg(target); c };
    command.spawn().map_err(|e| format!("Не удалось открыть папку: {e}"))?;
    Ok(())
}

#[tauri::command]
async fn open_generated_media_folder(app: AppHandle, state: State<'_, AppState>, media_kind: String) -> Result<String, String> {
    let config = state.config.read().await.clone();
    let workspace = tasks::resolve_workspace(&app, &config.workspace_dir)?;
    let (folder_name, configured) = match media_kind.as_str() {
        "image" => ("Images", config.image.output_dir.as_str()),
        "video" => ("Videos", config.video.output_dir.as_str()),
        "audio" => ("Audio", config.audio.output_dir.as_str()),
        _ => return Err("Неизвестный тип папки результатов".into()),
    };
    let raw = PathBuf::from(configured.trim());
    let target = if configured.trim().is_empty() { workspace.join(folder_name) }
        else if raw.is_absolute() { raw } else { workspace.join(raw) };
    std::fs::create_dir_all(&target).map_err(|e| format!("Не удалось создать папку результатов {}: {e}", target.display()))?;
    let target = target.canonicalize().map_err(|e| format!("Не удалось определить фактическую папку результатов: {e}"))?;
    open_in_file_manager(target.to_string_lossy().to_string()).await?;
    Ok(target.to_string_lossy().to_string())
}

fn configured_voice_model_directory(
    workspace: Option<&Path>,
    configured: &str,
    engine_folder: &str,
    engine_label: &str,
) -> Result<PathBuf, String> {
    let configured = configured.trim();
    if configured.is_empty() {
        let workspace = workspace.ok_or_else(|| format!(
            "Для {engine_label} не указан путь к модели и не задана рабочая папка. Укажи путь в Параметрах. Каталоги автоматически не создаются."
        ))?;
        return Ok(workspace.join("Models").join(engine_folder));
    }

    let path = PathBuf::from(configured);
    let path = if path.is_absolute() {
        path
    } else {
        workspace.ok_or_else(|| format!(
            "Путь к {engine_label} задан относительно рабочей папки, но рабочая папка не настроена: {configured}"
        ))?.join(path)
    };

    if path.is_dir() {
        return Ok(path);
    }

    // Model configuration usually contains a file path; in that case open its
    // containing directory. For any other path, require that the folder exists.
    let model_extensions = ["onnx", "bin", "gguf", "safetensors", "pt", "pth"];
    let is_model_file = path.extension()
        .and_then(|value| value.to_str())
        .map(|value| model_extensions.iter().any(|extension| value.eq_ignore_ascii_case(extension)))
        .unwrap_or(false);
    if is_model_file {
        return path.parent().map(Path::to_path_buf).ok_or_else(|| format!(
            "Не удалось определить папку модели {engine_label}: {}", path.display()
        ));
    }

    Ok(path)
}

#[tauri::command]
async fn open_voice_models_folder(state: State<'_, AppState>, engine: String) -> Result<String, String> {
    let config = state.config.read().await.clone();
    // Read-only by design: no resolve_workspace(), create_dir_all(), or implicit
    // AppData fallback for a user-initiated folder-opening action.
    let workspace = if config.workspace_dir.trim().is_empty() {
        None
    } else {
        Some(PathBuf::from(config.workspace_dir.trim()))
    };
    let folder = match engine.as_str() {
        "synthesis" | "piper" => configured_voice_model_directory(
            workspace.as_deref(), &config.voice.piper_model_path, "SpeechSynthesis", "Speech synthesis"
        )?,
        "recognition" | "whisper" => configured_voice_model_directory(
            workspace.as_deref(), &config.voice.whisper_model_path, "SpeechRecognition", "Speech recognition"
        )?,
        "all" => {
            if let Some(root) = workspace.as_ref().map(|path| path.join("Models")).filter(|path| path.is_dir()) {
                root
            } else {
                let mut folders = Vec::new();
                if !config.voice.piper_model_path.trim().is_empty() {
                    folders.push(configured_voice_model_directory(
                        workspace.as_deref(), &config.voice.piper_model_path, "компонент синтеза речи", "компонент синтеза речи"
                    )?);
                }
                if !config.voice.whisper_model_path.trim().is_empty() {
                    folders.push(configured_voice_model_directory(
                        workspace.as_deref(), &config.voice.whisper_model_path, "компонент распознавания речи", "компонент распознавания речи"
                    )?);
                }
                match folders.as_slice() {
                    [only] => only.clone(),
                    [first, second] if first == second => first.clone(),
                    [first, second] => return Err(format!(
                        "Папки компонентов распознавания и синтеза различаются. Откройте нужную отдельно: синтез — {}; распознавание — {}",
                        first.display(), second.display()
                    )),
                    [] => {
                        let workspace = workspace.as_ref().ok_or_else(||
                            "Не задан путь к голосовым моделям или рабочая папка. Сначала укажи их в Параметрах. ASKOZERO ничего не создаёт.".to_string()
                        )?;
                        workspace.join("Models")
                    }
                    _ => unreachable!(),
                }
            }
        },
        _ => return Err("Неизвестный голосовой движок".into()),
    };
    if !folder.is_dir() {
        return Err(format!(
            "Указанная папка голосовых моделей не существует: {}. ASKOZERO ничего не создаёт. Укажи существующую папку или путь к файлу модели в Параметрах.",
            folder.display()
        ));
    }
    let folder = folder.canonicalize().map_err(|e| format!(
        "Не удалось определить фактическую папку голосовых моделей: {e}"
    ))?;
    open_in_file_manager(folder.to_string_lossy().to_string()).await?;
    Ok(folder.to_string_lossy().to_string())
}

fn install_crash_diagnostics() {
    const MAX_CRASH_LOG_BYTES: u64 = 2 * 1024 * 1024;
    let previous_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |panic_info| {
        // Crash logs follow the same selected data root as the rest of the app.
        // Never create a parallel ASKOZERO folder under LocalAppData/AppData.
        // A crash before the user chooses a storage location must not create
        // logs or an ASKOZERO_DATA folder on any inferred drive.
        let data_root = match selected_data_root_override() {
            Ok(Some(path)) => Some(path),
            Ok(None) | Err(_) => None,
        };
        let Some(data_root) = data_root else {
            previous_hook(panic_info);
            return;
        };
        let log_dir = data_root.join("logs");
        let log_path = log_dir.join("panic.log");
        let payload = panic_info.payload().downcast_ref::<&str>().copied()
            .or_else(|| panic_info.payload().downcast_ref::<String>().map(String::as_str))
            .unwrap_or("non-string panic payload");
        let location = panic_info.location().map(|location| {
            format!("{}:{}:{}", location.file(), location.line(), location.column())
        }).unwrap_or_else(|| "location unavailable".to_string());
        let timestamp = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
            .map(|value| value.as_secs()).unwrap_or_default();
        let message = qa_core::sanitize_diagnostic_message(&format!(
            "[{timestamp}] Rust panic at {location}: {payload}
"
        ));
        let _ = std::fs::create_dir_all(&log_dir);
        if std::fs::metadata(&log_path).is_ok_and(|metadata| metadata.len() > MAX_CRASH_LOG_BYTES) {
            let backup = log_dir.join("panic.log.1");
            let _ = std::fs::remove_file(&backup);
            let _ = std::fs::rename(&log_path, &backup);
        }
        if let Ok(mut file) = std::fs::OpenOptions::new().create(true).append(true).open(&log_path) {
            use std::io::Write as _;
            let _ = file.write_all(message.as_bytes());
        }
        previous_hook(panic_info);
    }));
}

// Rust/Tauri stack-safety: generated command futures in this application include
// several large async state machines. Tokio's default worker stack is 2 MiB,
// which is smaller than the largest frames observed in the matching Build 56
// PDB. Keep the runtime alive for the process lifetime and configure its worker
// stacks explicitly before Tauri initializes its global async runtime.
const TOKIO_WORKER_STACK_SIZE: usize = 8 * 1024 * 1024;
const TAURI_CONTEXT_STACK_SIZE: usize = 8 * 1024 * 1024;
static ASKOZERO_TOKIO_RUNTIME: OnceLock<tokio::runtime::Runtime> = OnceLock::new();

fn install_stack_safe_tokio_runtime() {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .thread_name("asko-tokio")
        .thread_stack_size(TOKIO_WORKER_STACK_SIZE)
        .enable_all()
        .build()
        .expect("Не удалось создать Tokio runtime с безопасным размером стека");
    let handle = runtime.handle().clone();
    if ASKOZERO_TOKIO_RUNTIME.set(runtime).is_err() {
        panic!("ASKOZERO Tokio runtime уже был установлен");
    }
    // Tauri documents that the underlying runtime must outlive the installed
    // handle. ASKOZERO_TOKIO_RUNTIME owns it until process shutdown.
    tauri::async_runtime::set(handle);
}

fn selected_tauri_directory_override(root: &Path) -> tauri::utils::config::AppDirectoriesOverride {
    tauri::utils::config::AppDirectoriesOverride::Directories(
        tauri::utils::config::AppDirectoryOverrides {
            config: Some(root.join("config")),
            data: Some(root.to_path_buf()),
            local_data: Some(root.join("webview2")),
            cache: Some(root.join("cache")),
            log: Some(root.join("logs")),
        }
    )
}

fn build_tauri_context_on_large_stack() -> tauri::Context<tauri::Wry> {
    std::thread::Builder::new()
        .name("asko-tauri-context".to_string())
        .stack_size(TAURI_CONTEXT_STACK_SIZE)
        .spawn(|| tauri::generate_context!())
        .expect("Не удалось создать поток для сборки Tauri Context")
        .join()
        .unwrap_or_else(|payload| -> tauri::Context<tauri::Wry> {
            std::panic::resume_unwind(payload)
        })
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    if let Err(error) = windows_shell::initialize_taskbar_identity() {
        eprintln!("[ASKOZERO][TASKBAR_IDENTITY] {error}");
    }

    let legacy_root_candidate = read_data_root_override();
    let pending_root_candidate = read_pending_data_root();
    let startup_root = if pending_root_candidate.is_some() { None } else { match selected_data_root_override() {
        Ok(Some(path)) => match prepare_selected_runtime_directories(&path) {
            Ok(()) => Some(path),
            Err(error) => {
                eprintln!("[Storage Root][UNAVAILABLE] {error}");
                None
            }
        },
        Ok(None) => None,
        Err(error) => {
            eprintln!("[Storage Root][INVALID_SELECTION] {error}");
            None
        }
    }};
    let mut context = build_tauri_context_on_large_stack();

    if let Some(root) = startup_root.as_ref() {
        // Tauri 2.12+ supports a runtime root override. This redirects app data,
        // config, cache, logs, plugins AND the default Windows WebView2 profile.
        context.config_mut().app.app_directories_override = Some(selected_tauri_directory_override(root));
        for window in context.config_mut().app.windows.iter_mut() {
            if window.label == "main" { window.create = true; }
        }
        eprintln!("[Storage Root][STARTUP_SELECTED] {}", root.display());
    } else {
        // Do not create WebView2 (and therefore do not create its default
        // LocalAppData profile) until the user explicitly chooses storage.
        for window in context.config_mut().app.windows.iter_mut() {
            window.create = false;
        }
        eprintln!("[Storage Root][USER_SELECTION_REQUIRED] No user-confirmed writable data root; no WebView window will be created.");
    }

    install_crash_diagnostics();
    install_stack_safe_tokio_runtime();
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .setup(move |app| {
            if let Some(pending_root) = pending_root_candidate.clone() {
                request_pending_storage_migration(app.handle().clone(), pending_root, legacy_root_candidate.clone());
                return Ok(());
            }
            if startup_root.is_none() {
                request_user_storage_root(app.handle().clone(), legacy_root_candidate.clone());
                return Ok(());
            }
            // Apply the branded icon directly to the primary native window.
            if let Some(window) = app.get_webview_window("main") {
                if let Some(icon) = app.default_window_icon().cloned() {
                    if let Err(error) = window.set_icon(icon) {
                        eprintln!("[ASKOZERO][WINDOW_ICON] Tauri small-icon assignment failed: {error}");
                    }
                } else {
                    eprintln!("[ASKOZERO][WINDOW_ICON] Tauri context has no decoded default window icon.");
                }
                if let Err(error) = windows_shell::apply_taskbar_window_icons(&window) {
                    eprintln!("[ASKOZERO][WINDOW_ICON] Native main-window pre-show icon verification failed: {error}");
                }
                if let Err(error) = window.show() {
                    eprintln!("[ASKOZERO][WINDOW_ICON] Main window could not be shown after icon initialization: {error}");
                } else if let Err(error) = windows_shell::apply_taskbar_window_icons(&window) {
                    eprintln!("[ASKOZERO][WINDOW_ICON] Native main-window post-show icon verification failed: {error}");
                }
                let icon_window = window.clone();
                window.on_window_event(move |event| {
                    if matches!(event, WindowEvent::Focused(true)) {
                        if let Err(error) = windows_shell::apply_taskbar_window_icons(&icon_window) {
                            eprintln!("[ASKOZERO][WINDOW_ICON] Focus-time taskbar icon reapply failed: {error}");
                        }
                    }
                });
            } else {
                return Err("Главное окно ASKOZERO не было создано после подтверждения выбранного хранилища.".into());
            }
            Ok(())
        })
        .manage(AppState::default())
        .invoke_handler(tauri::generate_handler![
            get_app_state, detach_live_workspace, close_live_workspace_window, reattach_live_workspace, restart_application, qa_get_status, record_frontend_error, clear_process_journal, load_chat_history, save_chat_history, allow_media_file, save_app_config, get_data_root, set_data_root, get_storage_info, prepare_workspace_folders, clear_workspace_cache, detect_local_servers, check_video_server, discover_models, start_profile_and_discover_models, discover_all_models, search_model_catalog, scan_local_models, verify_model_generation, scan_ai_assets, inspect_ai_paths, list_scan_roots,
            chat_stream, summarize_chat, stop_chat, deep_synthesis, start_training, start_image_generation, start_video_generation, start_audio_generation, stop_task, restart_managed_llama_profile, get_managed_llama_server_status, start_managed_llama_profile, stop_managed_llama_profile, check_speech_recognition_setup, transcribe_audio, synthesize_speech,
            inspect_training_pipeline, pick_training_path, discover_training_resources, create_training_demo_dataset, get_hardware_inventory, start_system_monitor, stop_system_monitor, assess_local_model, export_lora_adapter, merge_lora_adapter, save_training_sample, migrate_v04_data, read_image_preview, delete_generated_files, copy_generated_files, copy_to_dataset, open_in_file_manager, open_generated_media_folder, open_voice_models_folder
        ])
        .run(context)
        .expect("Не удалось запустить ASKOZERO AI Hub");
}


#[cfg(test)]
mod ai_discovery_tests {
    use super::{apply_preliminary_compatibility, classify_ai_asset, local_model_scan_path_identity, validate_local_model_scan_budget, validate_local_model_scan_paths, AiAsset};
    use std::path::Path;

    #[test]
    fn local_model_scan_rejects_empty_root_lists() {
        assert!(validate_local_model_scan_paths(&[]).is_err());
        assert!(validate_local_model_scan_paths(&[String::new(), "  ".to_string()]).is_err());
    }

    #[test]
    fn local_model_scan_rejects_too_many_roots_and_oversized_paths() {
        let too_many = (0..65).map(|index| format!("D:/models/{index}")).collect::<Vec<_>>();
        assert!(validate_local_model_scan_paths(&too_many).is_err());
        assert!(validate_local_model_scan_paths(&["x".repeat(32 * 1024 + 1)]).is_err());
    }

    #[test]
    fn local_model_scan_accepts_bounded_roots() {
        let roots = vec!["D:/models".to_string(), "E:/models".to_string()];
        assert!(validate_local_model_scan_paths(&roots).is_ok());
    }

    #[test]
    fn local_model_scan_enforces_all_global_and_depth_budgets() {
        assert!(validate_local_model_scan_budget(30_000, 2_000, 1_000).is_ok());
        assert!(validate_local_model_scan_budget(30_001, 2_000, 1_000).is_err());
        assert!(validate_local_model_scan_budget(30_000, 2_001, 1_000).is_err());
        assert!(validate_local_model_scan_budget(30_000, 2_000, 1_001).is_err());
    }

    #[test]
    fn local_model_scan_path_identity_is_case_insensitive_only_on_windows() {
        let upper = local_model_scan_path_identity(Path::new("D:/Models"));
        let lower = local_model_scan_path_identity(Path::new("d:/models"));
        if cfg!(windows) { assert_eq!(upper, lower); } else { assert_ne!(upper, lower); }
    }

    #[test]
    fn discovered_models_have_searchable_huggingface_sources() {
        let model = classify_ai_asset(Path::new("D:/AI/models/Qwen3-8B-Q5_K_M.gguf")).expect("GGUF should be detected");
        let source = model.source_url.as_deref().expect("model source should be present");
        assert!(source.starts_with("https://huggingface.co/models?search="));
        assert!(source.contains("Qwen3-8B-Q5_K_M"));
    }

    #[test]
    fn discovered_engines_have_official_project_sources() {
        let llama = classify_ai_asset(Path::new("D:/AI/llama.cpp/llama-server.exe")).expect("server should be detected");
        assert_eq!(llama.source_url.as_deref(), Some("https://github.com/ggml-org/llama.cpp"));
        let python = classify_ai_asset(Path::new("D:/Python/python.exe")).expect("python should be detected");
        assert_eq!(python.source_url.as_deref(), Some("https://www.python.org/downloads/windows/"));
    }

    #[test]
    fn every_discovered_asset_kind_has_a_source_url() {
        for (kind, name, host) in [
            ("model", "Qwen3", "huggingface.co"),
            ("model_component", "clip_l", "huggingface.co"),
            ("llm_server", "ollama", "github.com"),
            ("image_engine", "sd-cli", "github.com"),
            ("python_runtime", "python", "python.org"),
            ("video_engine", "comfyui", "github.com"),
            ("workflow", "example", "github.com"),
            ("media_tool", "unknown-tool", "github.com"),
        ] {
            let url = super::discovery_source_url(kind, name, Path::new("D:/AI/component"));
            assert!(url.starts_with("https://"));
            assert!(url.contains(host));
        }
    }

    #[test]
    fn huggingface_cache_paths_open_the_exact_repository_source() {
        let path = Path::new("D:/Users/User/.cache/huggingface/hub/models--Qwen--Qwen2.5-1.5B-Instruct/snapshots/abc/model.gguf");
        assert_eq!(super::huggingface_cached_repo_url(path).as_deref(), Some("https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct"));
    }

    #[test]
    fn discovered_assets_include_localization_detail_keys() {
        let asset = classify_ai_asset(Path::new("D:/AI/models/Qwen3-Q5_K_M.gguf")).expect("GGUF should be detected");
        assert_eq!(asset.details_key, "model_weights");
        assert!(asset.source_url.is_some());
    }

    #[test]
    fn detects_llama_server_and_gguf() {
        let server = classify_ai_asset(Path::new("D:/AI/llama.cpp/llama-server.exe")).expect("server should be detected");
        let model = classify_ai_asset(Path::new("D:/AI/models/Qwen3-8B-Q5_K_M.gguf")).expect("GGUF should be detected");
        assert_eq!(server.kind, "llm_server");
        assert_eq!(model.kind, "model");
        assert_eq!(model.format, "gguf");
    }

    #[test]
    fn detects_auxiliary_flux_components() {
        let clip = classify_ai_asset(Path::new("D:/AI/clip_l.safetensors")).expect("CLIP should be detected");
        let t5 = classify_ai_asset(Path::new("D:/AI/t5xxl-Q4_0.gguf")).expect("T5 should be detected");
        let vae = classify_ai_asset(Path::new("D:/AI/ae.safetensors")).expect("AE should be detected");
        assert_eq!(clip.kind, "model_component");
        assert_eq!(t5.kind, "model_component");
        assert_eq!(vae.kind, "model_component");
    }

    #[test]
    fn does_not_mark_unrelated_safetensors_as_incompatible_during_drive_scan() {
        let mut assets = vec![
            AiAsset { path: "llama-server.exe".into(), name: "llama-server.exe".into(), kind: "llm_server".into(), format: "exe".into(), status: "normal".into(), details: String::new(), details_key: String::new(), source_url: None },
            AiAsset { path: "model.safetensors".into(), name: "model".into(), kind: "model".into(), format: "safetensors".into(), status: "normal".into(), details: String::new(), details_key: String::new(), source_url: None },
        ];
        apply_preliminary_compatibility(&mut assets);
        assert_eq!(assets[0].status, "normal");
        assert_eq!(assets[1].status, "normal");
        assert!(assets[1].details.contains("другой совместимый движок"));
    }
}


#[cfg(test)]
mod temporary_file_cleanup_tests {
    use super::TemporaryFileCleanup;
    use uuid::Uuid;

    #[test]
    fn temporary_files_are_removed_when_the_operation_exits() {
        let path = std::env::temp_dir().join(format!("askozero-temp-cleanup-{}.tmp", Uuid::new_v4()));
        std::fs::write(&path, b"temporary test data").expect("create temporary file");
        {
            let _cleanup = TemporaryFileCleanup::new(path.clone());
            assert!(path.is_file());
        }
        assert!(!path.exists(), "temporary file must be removed when the guard is dropped");
    }
}

#[cfg(test)]
mod audio_input_limits_tests {
    use super::{validate_audio_base64_size, MAX_AUDIO_BASE64_CHARS};

    #[test]
    fn accepts_the_exact_encoded_limit() {
        assert!(validate_audio_base64_size(MAX_AUDIO_BASE64_CHARS).is_ok());
    }

    #[test]
    fn rejects_oversized_audio_before_base64_decoding() {
        assert!(validate_audio_base64_size(MAX_AUDIO_BASE64_CHARS + 1).is_err());
    }
}

#[cfg(test)]
mod endpoint_security_tests {
    use super::{endpoint_is_loopback, validate_remote_http};

    #[test]
    fn loopback_http_is_allowed_without_override() {
        for endpoint in [
            "http://127.0.0.1:8080",
            "http://127.0.0.1:9931",
            "http://localhost:11434",
            "http://api.localhost:11434",
            "http://[::1]:8188",
        ] {
            let url = url::Url::parse(endpoint).expect("valid URL");
            assert!(endpoint_is_loopback(&url));
            assert!(validate_remote_http("test", endpoint, false).is_ok());
        }
    }

    #[test]
    fn remote_http_requires_explicit_override() {
        assert!(validate_remote_http("test", "http://192.0.2.10:8080", false).is_err());
        assert!(validate_remote_http("test", "http://192.0.2.10:8080", true).is_ok());
    }

    #[test]
    fn remote_https_is_allowed() {
        assert!(validate_remote_http("test", "https://example.com/v1", false).is_ok());
    }
}

#[cfg(test)]
mod bounded_json_persistence_tests {
    use super::{write_json_atomic, BoundedJsonBuffer};
    use std::io::Write;
    use uuid::Uuid;

    #[test]
    fn bounded_json_buffer_accepts_exact_limit_and_rejects_next_write() {
        let mut buffer = BoundedJsonBuffer::new(4);
        buffer.write_all(b"1234").unwrap();
        assert_eq!(buffer.bytes, b"1234");
        assert!(buffer.write_all(b"5").is_err());
        assert!(buffer.exceeded);
        assert_eq!(buffer.bytes, b"1234");
    }

    #[test]
    fn oversized_json_does_not_replace_existing_data_or_leave_temp_files() {
        let root = std::env::temp_dir().join(format!("askozero-json-limit-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("history.json");
        std::fs::write(&path, b"previous-good-data").unwrap();
        let payload = serde_json::json!({"threads": [], "oversized": "x".repeat(128)});
        assert!(write_json_atomic(&path, &payload, 32, false).is_err());
        assert_eq!(std::fs::read(&path).unwrap(), b"previous-good-data");
        assert_eq!(std::fs::read_dir(&root).unwrap().count(), 1);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn successful_json_commit_keeps_a_backup_and_removes_temp_file() {
        let root = std::env::temp_dir().join(format!("askozero-json-commit-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("app_config.json");
        std::fs::write(&path, br#"{"version":1}"#).unwrap();
        let payload = serde_json::json!({"version": 2});
        write_json_atomic(&path, &payload, 1024, true).unwrap();
        let current: serde_json::Value = serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
        let backup = path.with_extension("json.bak");
        let previous: serde_json::Value = serde_json::from_slice(&std::fs::read(&backup).unwrap()).unwrap();
        assert_eq!(current["version"], 2);
        assert_eq!(previous["version"], 1);
        assert_eq!(std::fs::read_dir(&root).unwrap().count(), 2);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn invalid_primary_is_preserved_and_does_not_replace_a_valid_backup() {
        let root = std::env::temp_dir().join(format!("askozero-json-recovery-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("app_config.json");
        let backup = path.with_extension("json.bak");
        std::fs::write(&path, b"{corrupt-primary").unwrap();
        std::fs::write(&backup, br#"{"version":1}"#).unwrap();
        let payload = serde_json::json!({"version": 2});
        write_json_atomic(&path, &payload, 1024, false).unwrap();
        let current: serde_json::Value = serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
        let previous: serde_json::Value = serde_json::from_slice(&std::fs::read(&backup).unwrap()).unwrap();
        assert_eq!(current["version"], 2);
        assert_eq!(previous["version"], 1);
        let corrupt_files = std::fs::read_dir(&root).unwrap()
            .filter_map(Result::ok)
            .filter(|entry| entry.file_name().to_string_lossy().contains(".corrupt"))
            .count();
        assert_eq!(corrupt_files, 1);
        std::fs::remove_dir_all(root).unwrap();
    }
}


#[cfg(test)]
mod chat_history_recovery_tests {
    use super::load_chat_history_from_files;
    use uuid::Uuid;

    fn test_paths(label: &str) -> (std::path::PathBuf, std::path::PathBuf, std::path::PathBuf) {
        let root = std::env::temp_dir().join(format!("askozero-history-{label}-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        (root.clone(), root.join("history.json"), root.join("history.json.bak"))
    }

    #[test]
    fn corrupt_primary_history_recovers_from_backup_without_rewriting_sources() {
        let (root, primary, backup) = test_paths("corrupt");
        std::fs::write(&primary, b"{broken json").unwrap();
        let backup_bytes = br#"{"threads":[{"id":"preserved"}],"activeId":"preserved"}"#;
        std::fs::write(&backup, backup_bytes).unwrap();
        let loaded = load_chat_history_from_files(&primary, &backup, 1024).unwrap();
        assert_eq!(loaded["threads"][0]["id"], "preserved");
        assert_eq!(std::fs::read(&primary).unwrap(), b"{broken json");
        assert_eq!(std::fs::read(&backup).unwrap(), backup_bytes);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn oversized_primary_history_recovers_from_bounded_backup() {
        let (root, primary, backup) = test_paths("oversized");
        std::fs::write(&primary, b"x".repeat(128)).unwrap();
        std::fs::write(&backup, br#"{"threads":[],"activeId":"backup"}"#).unwrap();
        let loaded = load_chat_history_from_files(&primary, &backup, 64).unwrap();
        assert_eq!(loaded["activeId"], "backup");
        assert_eq!(std::fs::read(&primary).unwrap(), b"x".repeat(128));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn missing_history_and_backup_return_an_empty_history() {
        let (root, primary, backup) = test_paths("missing");
        let loaded = load_chat_history_from_files(&primary, &backup, 1024).unwrap();
        assert_eq!(loaded["threads"].as_array().unwrap().len(), 0);
        assert_eq!(loaded["activeId"], "");
        std::fs::remove_dir_all(root).unwrap();
    }
}


#[cfg(test)]
mod config_recovery_tests {
    use super::load_config_from_files;
    use crate::config::AppConfig;
    use uuid::Uuid;

    fn test_paths(label: &str) -> (std::path::PathBuf, std::path::PathBuf, std::path::PathBuf) {
        let root = std::env::temp_dir().join(format!("askozero-config-{label}-{}", Uuid::new_v4().simple()));
        std::fs::create_dir_all(&root).unwrap();
        (root.clone(), root.join("app_config.json"), root.join("app_config.json.bak"))
    }

    #[test]
    fn oversized_primary_config_recovers_from_valid_backup() {
        let (root, primary, backup) = test_paths("oversized");
        std::fs::write(&primary, b"x".repeat(128)).unwrap();
        let mut previous = AppConfig::default();
        previous.assistant_name = "Preserved backup".into();
        std::fs::write(&backup, serde_json::to_vec(&previous).unwrap()).unwrap();
        let loaded = load_config_from_files(&primary, &backup, 4096).unwrap();
        assert_eq!(loaded.assistant_name, "Preserved backup");
        assert_eq!(std::fs::read(&primary).unwrap(), b"x".repeat(128));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn corrupt_primary_config_recovers_without_rewriting_backup() {
        let (root, primary, backup) = test_paths("corrupt");
        std::fs::write(&primary, b"{invalid").unwrap();
        let mut previous = AppConfig::default();
        previous.assistant_name = "Backup remains intact".into();
        let backup_bytes = serde_json::to_vec(&previous).unwrap();
        std::fs::write(&backup, &backup_bytes).unwrap();
        let loaded = load_config_from_files(&primary, &backup, 4096).unwrap();
        assert_eq!(loaded.assistant_name, "Backup remains intact");
        assert_eq!(std::fs::read(&backup).unwrap(), backup_bytes);
        std::fs::remove_dir_all(root).unwrap();
    }
}

#[cfg(test)]
mod persistence_lock_cancellation_tests {
    use std::sync::{mpsc, Arc};
    use tokio::sync::Mutex;

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn owned_io_guard_stays_held_until_blocking_task_finishes_after_join_handle_drop() {
        let lock = Arc::new(Mutex::new(()));
        let guard = lock.clone().lock_owned().await;
        let (started_tx, started_rx) = mpsc::channel();
        let (release_tx, release_rx) = mpsc::channel();

        let blocking_task = tokio::task::spawn_blocking(move || {
            let _guard = guard;
            started_tx.send(()).expect("test receiver remains available");
            release_rx.recv().expect("test releases blocking operation");
        });

        // Do not block a Tokio worker while waiting for the synchronous task to start.
        tokio::task::spawn_blocking(move || started_rx.recv())
            .await
            .expect("start notification task joins")
            .expect("blocking operation started");

        // Dropping a JoinHandle detaches spawn_blocking work; the owned guard must
        // remain inside that work and must not be released with the async waiter.
        drop(blocking_task);
        assert!(lock.try_lock().is_err(), "lock must remain held during blocking I/O");

        release_tx.send(()).expect("blocking operation is still waiting");
        // This only completes after the blocking closure drops its owned guard.
        let _after_commit = lock.clone().lock_owned().await;
    }
}



#[cfg(test)]
mod installer_data_path_boundary_tests {
    use super::ensure_data_root_is_separate_from_installation;
    use std::path::Path;

    #[test]
    fn refuses_data_root_inside_or_equal_to_application_installation() {
        let install = Path::new("/opt/asko/ASKOZERO");
        assert!(ensure_data_root_is_separate_from_installation(
            Path::new("/opt/asko/ASKOZERO/ASKOZERO_DATA"), install
        ).is_err());
        assert!(ensure_data_root_is_separate_from_installation(install, install).is_err());
    }

    #[test]
    fn allows_sibling_data_folder_with_shared_name_prefix() {
        let install = Path::new("/opt/ASKOZERO");
        let user_data = Path::new("/opt/ASKOZERO_DATA");
        assert!(ensure_data_root_is_separate_from_installation(user_data, install).is_ok());
    }
}
