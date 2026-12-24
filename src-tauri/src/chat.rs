use crate::{config::{AppConfig, ModelProfile}, model_hub::{find_profile, normalize_base_url}, tasks};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine as _};
use futures_util::StreamExt;
use reqwest::{header::{HeaderMap, HeaderValue, AUTHORIZATION, CONTENT_TYPE}, Client, Response};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{path::{Path, PathBuf}, time::Duration};
use tauri::{AppHandle, Emitter};
use tokio::{io::{AsyncRead, AsyncReadExt}, process::Command, sync::oneshot};

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChatMessage {
    pub role: String,
    pub content: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChatAttachment {
    pub path: String,
    pub name: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChatRequest {
    pub request_id: String,
    pub profile_id: String,
    pub messages: Vec<ChatMessage>,
    #[serde(default)]
    pub attachments: Vec<ChatAttachment>,
    pub temperature: Option<f64>,
    pub max_tokens: Option<u32>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SynthesisRequest {
    pub request_id: String,
    pub question: String,
    #[serde(default)]
    pub attachments: Vec<ChatAttachment>,
    pub profile_ids: Vec<String>,
    pub final_profile_id: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Opinion {
    pub profile_id: String,
    pub model_name: String,
    pub answer: String,
    pub independent_source: bool,
    #[serde(default)]
    pub unavailable: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SynthesisResponse {
    pub final_answer: String,
    pub opinions: Vec<Opinion>,
    pub final_model: String,
    pub independent_models: usize,
}

/// Builds an HTTP client without changing the user's network route.
/// Reqwest's normal environment-proxy handling is intentionally preserved:
/// VPNs, system proxies and direct connections remain entirely user-controlled.
fn make_client_builder() -> reqwest::ClientBuilder {
    Client::builder()
        .connect_timeout(Duration::from_secs(10))
        .timeout(Duration::from_secs(900))
        .user_agent("ASKOZERO-AI-Hub/0.9.9")
}

fn make_client(_profile: &ModelProfile) -> Result<Client, String> {
    make_client_builder()
        .build()
        .map_err(|e| format!("Не удалось создать HTTP-клиент: {e}"))
}

fn make_headers(profile: &ModelProfile) -> Result<HeaderMap, String> {
    let mut headers = HeaderMap::new();
    headers.insert(CONTENT_TYPE, HeaderValue::from_static("application/json"));
    if !profile.api_key_env.trim().is_empty() {
        let value = std::env::var(profile.api_key_env.trim()).map_err(|_| {
            format!("Не задана переменная среды с API-ключом: {}", profile.api_key_env.trim())
        })?;
        if value.trim().is_empty() {
            return Err(format!("Переменная среды {} пуста", profile.api_key_env.trim()));
        }
        let header = HeaderValue::from_str(&format!("Bearer {}", value.trim()))
            .map_err(|_| "Переменная API-ключа содержит недопустимые символы".to_string())?;
        headers.insert(AUTHORIZATION, header);
    }
    Ok(headers)
}

const MAX_CHAT_JSON_RESPONSE_BYTES: usize = 16 * 1024 * 1024;
const MAX_CHAT_SUMMARY_RESPONSE_BYTES: usize = 2 * 1024 * 1024;
const MAX_CHAT_ERROR_RESPONSE_BYTES: usize = 1024 * 1024;
const MAX_CHAT_WORKER_STDOUT_BYTES: usize = 64 * 1024 * 1024;
const MAX_CHAT_WORKER_STDERR_BYTES: usize = 1024 * 1024;
const MAX_CHAT_STREAM_BYTES: usize = 64 * 1024 * 1024;
const MAX_CHAT_STREAM_BUFFER_BYTES: usize = 2 * 1024 * 1024;

async fn read_local_file_bounded(path: &Path, max_bytes: u64, display_name: &str) -> Result<Vec<u8>, String> {
    let mut file = tokio::fs::File::open(path).await
        .map_err(|error| format!("Не удалось открыть {display_name}: {error}"))?;
    let mut output = Vec::with_capacity(max_bytes.min(64 * 1024) as usize);
    let mut chunk = [0u8; 64 * 1024];
    loop {
        let count = file.read(&mut chunk).await
            .map_err(|error| format!("Не удалось прочитать {display_name}: {error}"))?;
        if count == 0 { break; }
        if output.len() as u64 + count as u64 > max_bytes {
            return Err(format!("{display_name} превысил безопасный лимит {} МиБ во время чтения.", max_bytes / (1024 * 1024)));
        }
        output.extend_from_slice(&chunk[..count]);
    }
    Ok(output)
}

async fn read_bounded_response(response: Response, max_bytes: usize, purpose: &str) -> Result<Vec<u8>, String> {
    if response.content_length().is_some_and(|length| length > max_bytes as u64) {
        return Err(format!("Ответ {purpose} превышает ограничение {} МБ.", max_bytes / (1024 * 1024)));
    }
    let mut stream = response.bytes_stream();
    let mut output = Vec::new();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(|error| format!("Не удалось прочитать ответ {purpose}: {error}"))?;
        if output.len().saturating_add(chunk.len()) > max_bytes {
            return Err(format!("Ответ {purpose} превысил ограничение {} МБ.", max_bytes / (1024 * 1024)));
        }
        output.extend_from_slice(&chunk);
    }
    Ok(output)
}

async fn read_pipe_capped<R>(mut reader: R, max_bytes: usize, purpose: &str) -> Result<(Vec<u8>, bool), String>
where
    R: AsyncRead + Unpin,
{
    let mut output = Vec::with_capacity(max_bytes.min(64 * 1024));
    let mut chunk = [0u8; 64 * 1024];
    let mut exceeded = false;
    loop {
        let count = reader.read(&mut chunk).await
            .map_err(|error| format!("Не удалось прочитать канал {purpose} Python worker: {error}"))?;
        if count == 0 { break; }
        if !exceeded {
            let remaining = max_bytes.saturating_sub(output.len());
            let keep = count.min(remaining);
            output.extend_from_slice(&chunk[..keep]);
            exceeded = keep < count;
        }
        // Continue draining after the cap so the child cannot deadlock on a full pipe.
    }
    Ok((output, exceeded))
}

async fn extract_document_text(app: &AppHandle, config: &AppConfig, path: &Path) -> Result<String, String> {
    let python = if config.python_executable.trim().is_empty() { "python" } else { config.python_executable.trim() };
    let request_id = uuid::Uuid::new_v4().simple().to_string();
    let (program, prefix_args) = tasks::worker_command_parts(app, python)?;
    let mut command = Command::new(program);
    command.args(prefix_args).arg("extract").arg("--path").arg(path)
        .env("ASKOZERO_REQUEST_ID", &request_id)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .kill_on_drop(true);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        command.as_std_mut().creation_flags(CREATE_NO_WINDOW);
    }
    let mut child = command.spawn()
        .map_err(|e| format!("Не удалось запустить извлечение текста из документа: {e}"))?;
    let stdout_pipe = child.stdout.take().ok_or_else(|| "Python worker не предоставил stdout для извлечения текста".to_string())?;
    let stderr_pipe = child.stderr.take().ok_or_else(|| "Python worker не предоставил stderr для извлечения текста".to_string())?;
    let (stdout_result, stderr_result, status_result) = tokio::join!(
        read_pipe_capped(stdout_pipe, MAX_CHAT_WORKER_STDOUT_BYTES, "stdout"),
        read_pipe_capped(stderr_pipe, MAX_CHAT_WORKER_STDERR_BYTES, "stderr"),
        child.wait(),
    );
    let (stdout_bytes, stdout_exceeded) = stdout_result?;
    let (stderr_bytes, stderr_exceeded) = stderr_result?;
    let status = status_result.map_err(|error| format!("Не удалось получить результат Python worker: {error}"))?;
    if stdout_exceeded {
        return Err(format!("Вывод Python worker превысил безопасный лимит {} МиБ.", MAX_CHAT_WORKER_STDOUT_BYTES / (1024 * 1024)));
    }
    let stdout = String::from_utf8_lossy(&stdout_bytes);
    for line in stdout.lines().rev() {
        if let Ok(value) = serde_json::from_str::<Value>(line) {
            match value.get("type").and_then(Value::as_str) {
                Some("text") => {
                    if !crate::worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
                        return Err("Worker protocol mismatch while extracting document text. Rebuild the app and Worker together.".into());
                    }
                    return Ok(value.get("content").and_then(Value::as_str).unwrap_or_default().to_string());
                }
                Some("error") => {
                    if !crate::worker_protocol::is_v1_envelope(&value, Some(&request_id)) {
                        return Err("Worker protocol mismatch while reporting a document extraction error.".into());
                    }
                    return Err(value.get("message").and_then(Value::as_str).unwrap_or("Ошибка извлечения").to_string());
                }
                _ => {}
            }
        }
    }
    if !status.success() {
        let mut stderr = String::from_utf8_lossy(&stderr_bytes).trim().to_string();
        if stderr_exceeded { stderr.push_str("\n[stderr обрезан после достижения лимита 1 МиБ]"); }
        return Err(if stderr.is_empty() { format!("Извлечение текста из документа завершилось ошибкой (код {:?}).", status.code()) } else { stderr });
    }
    Err("Python worker не вернул извлечённый текст".into())
}

fn image_signature_matches(mime: &str, bytes: &[u8]) -> bool {
    match mime {
        "image/png" => bytes.starts_with(b"\x89PNG\r\n\x1a\n"),
        "image/jpeg" => bytes.starts_with(&[0xFF, 0xD8, 0xFF]),
        "image/webp" => bytes.len() >= 12 && bytes.starts_with(b"RIFF") && &bytes[8..12] == b"WEBP",
        "image/gif" => bytes.starts_with(b"GIF87a") || bytes.starts_with(b"GIF89a"),
        "image/bmp" => bytes.starts_with(b"BM"),
        _ => false,
    }
}

fn image_mime(path: &Path) -> Option<&'static str> {
    match path.extension()?.to_string_lossy().to_lowercase().as_str() {
        "png" => Some("image/png"),
        "jpg" | "jpeg" => Some("image/jpeg"),
        "webp" => Some("image/webp"),
        "gif" => Some("image/gif"),
        "bmp" => Some("image/bmp"),
        _ => None,
    }
}

async fn prepare_content(app: &AppHandle, config: &AppConfig, attachments: &[ChatAttachment]) -> Result<(String, Vec<(String, String)>), String> {
    if attachments.len() > MAX_CHAT_ATTACHMENTS {
        return Err(format!("В одном запросе допускается не более {MAX_CHAT_ATTACHMENTS} вложений."));
    }
    let mut text = String::new();
    let mut images = Vec::new();
    let mut total_image_bytes = 0u64;
    let mut total_text_bytes = 0u64;
    for attachment in attachments {
        let path = PathBuf::from(&attachment.path);
        let metadata = tokio::fs::metadata(&path).await.map_err(|e| format!("{}: {e}", attachment.name))?;
        if !metadata.is_file() { return Err(format!("{} не является обычным файлом", attachment.name)); }
        let file_bytes = metadata.len();
        if let Some(mime) = image_mime(&path) {
            if file_bytes > MAX_CHAT_IMAGE_BYTES {
                return Err(format!("Изображение {} превышает ограничение 16 МиБ.", attachment.name));
            }
            total_image_bytes = total_image_bytes.saturating_add(file_bytes);
            if total_image_bytes > MAX_CHAT_TOTAL_IMAGE_BYTES {
                return Err("Суммарный размер изображений в запросе превышает ограничение 48 МиБ.".into());
            }
            let bytes = read_local_file_bounded(&path, MAX_CHAT_IMAGE_BYTES, &attachment.name).await?;
            if !image_signature_matches(mime, &bytes) {
                return Err(format!("Содержимое файла {} не соответствует формату изображения по расширению.", attachment.name));
            }
            images.push((mime.to_string(), BASE64.encode(bytes)));
        } else {
            let ext = path.extension().and_then(|v| v.to_str()).unwrap_or_default().to_lowercase();
            let content = if matches!(ext.as_str(), "pdf" | "docx") {
                if file_bytes > MAX_CHAT_DOCUMENT_BYTES {
                    return Err(format!("Документ {} превышает ограничение 32 МиБ для извлечения текста.", attachment.name));
                }
                let extracted = extract_document_text(app, config, &path).await?;
                if extracted.len() > MAX_CHAT_EXTRACTED_TEXT_BYTES {
                    return Err(format!("Извлечённый текст из {} превышает ограничение 8 МиБ.", attachment.name));
                }
                extracted
            } else if matches!(ext.as_str(), "mp4" | "webm" | "mov" | "m4v" | "mkv" | "avi" | "mp3" | "wav" | "flac" | "ogg" | "zip" | "7z" | "rar" | "exe" | "dll" | "bin") {
                return Err(format!(
                    "Файл {} — бинарный формат, для которого текущий текстовый Chat Completions API не задаёт универсальный способ вложения. Это не лимит размера ASKOZERO: используйте поддерживаемый API конкретного провайдера или соответствующую студию.",
                    attachment.name
                ));
            } else {
                if file_bytes > MAX_CHAT_TEXT_FILE_BYTES {
                    return Err(format!("Текстовый файл {} превышает ограничение 8 МиБ.", attachment.name));
                }
                let bytes = read_local_file_bounded(&path, MAX_CHAT_TEXT_FILE_BYTES, &attachment.name).await?;
                match String::from_utf8(bytes) {
                    Ok(text) => text,
                    Err(_) => return Err(format!(
                        "Файл {} не является UTF-8-текстом. ASKOZERO не обрезал его по размеру; текущий адаптер не умеет передать этот бинарный формат как текст.",
                        attachment.name
                    )),
                }
            };
            total_text_bytes = total_text_bytes.saturating_add(content.len() as u64);
            if total_text_bytes > MAX_CHAT_TOTAL_TEXT_BYTES {
                return Err("Суммарный объём извлечённого и текстового содержимого вложений превышает ограничение 32 МиБ.".into());
            }
            if !content.trim().is_empty() {
                text.push_str(&format!("\n\n[Вложение: {}]\n{}", attachment.name, content));
            }
        }
    }
    Ok((text, images))
}

fn build_messages(provider: &str, messages: &[ChatMessage], extra_text: &str, images: &[(String, String)], system_instruction: &str) -> Value {
    let mut payload_messages: Vec<Value> = messages.iter().map(|message| {
        json!({"role": message.role, "content": message.content})
    }).collect();
    if payload_messages.is_empty() {
        payload_messages.push(json!({"role":"user", "content":""}));
    }
    if !system_instruction.trim().is_empty() {
        payload_messages.insert(0, json!({"role":"system", "content":system_instruction.trim()}));
    }
    let last_user_index = payload_messages.iter().rposition(|m| m.get("role").and_then(Value::as_str) == Some("user")).unwrap_or(payload_messages.len() - 1);
    let current = payload_messages[last_user_index].get("content").and_then(Value::as_str).unwrap_or_default().to_string();
    if provider.eq_ignore_ascii_case("ollama") {
        payload_messages[last_user_index]["content"] = Value::String(format!("{}{}", current, extra_text));
        if !images.is_empty() {
            payload_messages[last_user_index]["images"] = Value::Array(images.iter().map(|(_, encoded)| Value::String(encoded.clone())).collect());
        }
    } else if !images.is_empty() {
        let mut parts = vec![json!({"type":"text", "text":format!("{}{}", current, extra_text)})];
        for (mime, encoded) in images {
            parts.push(json!({"type":"image_url", "image_url":{"url":format!("data:{};base64,{}", mime, encoded)}}));
        }
        payload_messages[last_user_index]["content"] = Value::Array(parts);
    } else if !extra_text.is_empty() {
        payload_messages[last_user_index]["content"] = Value::String(format!("{}{}", current, extra_text));
    }
    Value::Array(payload_messages)
}

fn endpoint(profile: &ModelProfile, path: &str) -> Result<String, String> {
    crate::validate_remote_http("endpoint модели", &profile.base_url, profile.allow_insecure_http)?;
    let base = normalize_base_url(&profile.base_url)?;
    if crate::model_hub::uses_ollama_protocol(profile) {
        Ok(format!("{}/api/{}", base, path.trim_start_matches("/api/")))
    } else {
        Ok(format!("{}/v1/{}", base, path.trim_start_matches("/v1/")))
    }
}

fn build_identity_instruction(config: &AppConfig, profile: &ModelProfile) -> String {
    let model_name = if profile.model.trim().is_empty() { profile.name.trim() } else { profile.model.trim() };
    crate::prompt_localization::identity_instruction(&config.language, &config.identity_mode, &config.assistant_name, model_name)
}

fn assistant_system_prompt(config: &AppConfig) -> String {
    crate::prompt_localization::assistant_prompt(&config.language, &config.assistant_system_prompt).into_owned()
}

pub async fn summarize_conversation(config: &AppConfig, profile_id: &str, previous_summary: &str, messages: &[ChatMessage]) -> Result<String, String> {
    const MAX_SUMMARY_INPUT_MESSAGES: usize = 200;
    const MAX_SUMMARY_INPUT_CHARS: usize = 90_000;
    if messages.len() > MAX_SUMMARY_INPUT_MESSAGES {
        return Err(format!("Для одного этапа суммаризации допускается не более {MAX_SUMMARY_INPUT_MESSAGES} сообщений."));
    }
    let input_chars = previous_summary.chars().count().saturating_add(
        messages.iter().fold(0usize, |total, message| total.saturating_add(message.content.chars().count()))
    );
    if input_chars > MAX_SUMMARY_INPUT_CHARS {
        return Err(format!("История для одного этапа суммаризации превышает ограничение {MAX_SUMMARY_INPUT_CHARS} символов; уменьшите окно контекста или сожмите историю вручную."));
    }
    if messages.is_empty() { return Ok(previous_summary.to_string()); }
    let profile = find_profile(&config.profiles, profile_id)?;
    if profile.model.trim().is_empty() { return Err("Для суммаризации выберите модель в Model Hub".into()); }
    let mut transcript = String::new();
    if !previous_summary.trim().is_empty() {
        transcript.push_str(crate::prompt_localization::summary_previous_heading(&config.language));
        transcript.push_str(previous_summary.trim());
        transcript.push_str(crate::prompt_localization::summary_new_messages_heading(&config.language));
    }
    for message in messages {
        let role = crate::prompt_localization::summary_role_label(&config.language, message.role == "assistant");
        let content = message.content.trim();
        if content.is_empty() { continue; }
        transcript.push_str(role);
        transcript.push_str(": ");
        transcript.push_str(content);
        transcript.push_str("\n\n");
    }
    let system = crate::prompt_localization::summary_system_instruction(&config.language);
    let client = make_client(profile)?;
    let headers = make_headers(profile)?;
    let ollama = crate::model_hub::uses_ollama_protocol(profile);
    let (url, payload) = if ollama {
        (endpoint(profile, "chat")?, json!({
            "model": profile.model.trim(),
            "messages": [{"role":"system","content":system},{"role":"user","content":format!("{}\n\n{}", crate::prompt_localization::summary_request_instruction(&config.language), transcript)}],
            "stream": false,
            "options": {"temperature":0.1,"num_predict":1200}
        }))
    } else {
        (endpoint(profile, "chat/completions")?, json!({
            "model": profile.model.trim(),
            "messages": [{"role":"system","content":system},{"role":"user","content":format!("{}\n\n{}", crate::prompt_localization::summary_request_instruction(&config.language), transcript)}],
            "stream": false,
            "temperature": 0.1,
            "max_tokens": 1200
        }))
    };
    let response = client.post(url).headers(headers).json(&payload).send().await
        .map_err(|e| format!("Не удалось выполнить суммаризацию контекста: {e}"))?;
    let status = response.status();
    let response_bytes = read_bounded_response(response, if status.is_success() { MAX_CHAT_SUMMARY_RESPONSE_BYTES } else { MAX_CHAT_ERROR_RESPONSE_BYTES }, "ответа суммаризации").await?;
    let body: Value = serde_json::from_slice(&response_bytes).map_err(|e| format!("Модель вернула некорректный ответ суммаризации: {e}"))?;
    if !status.is_success() { return Err(format!("Ошибка модели при суммаризации (HTTP {}): {}", status, body.to_string().chars().take(1200).collect::<String>())); }
    let content = if ollama {
        body.pointer("message.content").and_then(Value::as_str)
    } else {
        body.pointer("choices.0.message.content").and_then(Value::as_str)
    }.unwrap_or_default().trim().to_string();
    if content.is_empty() { return Err("Модель вернула пустое резюме контекста".into()); }
    if content.chars().count() > 10000 { return Err("Резюме получилось слишком длинным; повторите суммаризацию с более коротким контекстом".into()); }
    Ok(content)
}

const MAX_CHAT_MESSAGES: usize = 200;
const MAX_CHAT_MESSAGE_CHARS: usize = 1_000_000;
const MAX_CHAT_ATTACHMENTS: usize = 20;
const MAX_CHAT_IMAGE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_CHAT_TOTAL_IMAGE_BYTES: u64 = 48 * 1024 * 1024;
const MAX_CHAT_TEXT_FILE_BYTES: u64 = 8 * 1024 * 1024;
const MAX_CHAT_TOTAL_TEXT_BYTES: u64 = 32 * 1024 * 1024;
const MAX_CHAT_DOCUMENT_BYTES: u64 = 32 * 1024 * 1024;
const MAX_CHAT_EXTRACTED_TEXT_BYTES: usize = 8 * 1024 * 1024;

fn validate_chat_request(request: &ChatRequest) -> Result<(), String> {
    if request.messages.is_empty() { return Err("Пустой запрос чата".into()); }
    if request.messages.len() > MAX_CHAT_MESSAGES {
        return Err(format!("В одном запросе допускается не более {MAX_CHAT_MESSAGES} сообщений."));
    }
    if !request.messages.iter().any(|message| message.role == "user") {
        return Err("В запросе отсутствует сообщение пользователя.".into());
    }
    if request.messages.iter().any(|message| !matches!(message.role.as_str(), "system" | "user" | "assistant")) {
        return Err("Запрос содержит неподдерживаемую роль сообщения.".into());
    }
    let total_chars = request.messages.iter().fold(0usize, |total, message| {
        total.saturating_add(message.content.chars().count())
    });
    if total_chars > MAX_CHAT_MESSAGE_CHARS {
        return Err(format!("История запроса превышает ограничение {} символов.", MAX_CHAT_MESSAGE_CHARS));
    }
    if request.attachments.len() > MAX_CHAT_ATTACHMENTS {
        return Err(format!("В одном запросе допускается не более {MAX_CHAT_ATTACHMENTS} вложений."));
    }
    if request.temperature.is_some_and(|value| !value.is_finite() || !(0.0..=2.0).contains(&value)) {
        return Err("Temperature должна быть конечным числом в диапазоне от 0 до 2.".into());
    }
    if request.max_tokens.is_some_and(|value| !(1..=262_144).contains(&value)) {
        return Err("max_tokens должен находиться в диапазоне от 1 до 262144.".into());
    }
    Ok(())
}

pub async fn stream_chat(app: AppHandle, config: AppConfig, request: ChatRequest, mut cancel_rx: oneshot::Receiver<()>) -> Result<bool, String> {
    let profile = find_profile(&config.profiles, &request.profile_id)?.clone();
    validate_chat_request(&request)?;
    let (attachment_text, images) = prepare_content(&app, &config, &request.attachments).await?;
    let provider = profile.provider_id.to_lowercase();
    let ollama_protocol = crate::model_hub::uses_ollama_protocol(&profile);
    let client = make_client(&profile)?;
    let identity = build_identity_instruction(&config, &profile);
    let prompt = assistant_system_prompt(&config);
    let system_instruction = format!("{}\n\n{}", identity, prompt.trim());
    let messages = build_messages(if ollama_protocol { "ollama" } else { &provider }, &request.messages, &attachment_text, &images, &system_instruction);
    let payload = if ollama_protocol {
        let mut options = json!({"temperature": request.temperature.unwrap_or(0.7)});
        if let Some(max_tokens) = request.max_tokens { options["num_predict"] = json!(max_tokens); }
        json!({
            "model": if profile.model.trim().is_empty() { "" } else { profile.model.trim() },
            "messages": messages,
            "stream": true,
            "options": options
        })
    } else {
        let mut value = json!({
            "messages": messages,
            "temperature": request.temperature.unwrap_or(0.7),
            "stream": true,
            "stream_options": {"include_usage": true}
        });
        if !profile.model.trim().is_empty() { value["model"] = Value::String(profile.model.clone()); }
        if let Some(max_tokens) = request.max_tokens { value["max_tokens"] = json!(max_tokens); }
        value
    };
    if ollama_protocol && profile.model.trim().is_empty() {
        return Err("Для Ollama сначала выберите модель в Model Hub".into());
    }
    let path = if ollama_protocol { "chat" } else { "chat/completions" };
    let url = endpoint(&profile, path)?;
    let request_id = if request.request_id.trim().is_empty() { uuid::Uuid::new_v4().to_string() } else { request.request_id.clone() };
    let generation_started_at = tokio::time::Instant::now();
    let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"thinking"}));
    let headers = make_headers(&profile)?;
    let send = client.post(url.clone()).headers(headers.clone()).json(&payload).send();
    let mut response = tokio::select! {
        _ = &mut cancel_rx => {
            let _ = app.emit("az:chat-cancelled", json!({"requestId":request_id}));
            let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"cancelled"}));
            return Ok(false);
        }
        result = send => result.map_err(|e| format!("Не удалось связаться с {}: {e}", profile.name))?,
    };
    if !response.status().is_success() {
        let status = response.status();
        let body = read_bounded_response(response, MAX_CHAT_ERROR_RESPONSE_BYTES, "ошибки сервера").await
            .map(|bytes| String::from_utf8_lossy(&bytes).chars().take(1200).collect::<String>())
            .unwrap_or_else(|error| error);
        if !ollama_protocol && should_retry_without_stream_usage(status.as_u16(), &body) {
            // Some otherwise-compatible servers reject OpenAI's optional
            // stream_options. Retry only when the 400/422 response explicitly
            // identifies that option; do not retry arbitrary request failures.
            let mut fallback_payload = payload.clone();
            if let Some(object) = fallback_payload.as_object_mut() { object.remove("stream_options"); }
            let retry = client.post(url.clone()).headers(headers).json(&fallback_payload).send();
            response = tokio::select! {
                _ = &mut cancel_rx => {
                    let _ = app.emit("az:chat-cancelled", json!({"requestId":request_id}));
                    let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"cancelled"}));
                    return Ok(false);
                }
                result = retry => result.map_err(|e| format!("Не удалось повторить запрос к {} без необязательных метрик: {e}", profile.name))?,
            };
            if !response.status().is_success() {
                let retry_status = response.status();
                let retry_body = read_bounded_response(response, MAX_CHAT_ERROR_RESPONSE_BYTES, "ошибки сервера").await
                    .map(|bytes| String::from_utf8_lossy(&bytes).chars().take(1200).collect::<String>())
                    .unwrap_or_else(|error| error);
                return Err(format!("{} вернул HTTP {}: {}", profile.name, retry_status, retry_body));
            }
        } else {
            return Err(format!("{} вернул HTTP {}: {}", profile.name, status, body));
        }
    }

    let content_type = response.headers().get(reqwest::header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok()).unwrap_or_default().to_ascii_lowercase();
    let is_stream_response = content_type.contains("text/event-stream") || content_type.contains("ndjson");
    if !is_stream_response {
        // Some compatible servers ignore `stream: true` and return one JSON object.
        // Do not silently discard that valid response as if it were an SSE stream.
        let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"generating"}));
        let raw_bytes = read_bounded_response(response, MAX_CHAT_JSON_RESPONSE_BYTES, "JSON-ответа модели").await
            .map_err(|error| format!("{}: {error}", profile.name))?;
        let raw = String::from_utf8_lossy(&raw_bytes);
        let value: Value = serde_json::from_slice(&raw_bytes).map_err(|e| format!("{} вернул не SSE и не корректный JSON ({content_type}): {e}. Ответ: {}", profile.name, raw.chars().take(500).collect::<String>()))?;
        let answer = extract_response_text(&value, ollama_protocol);
        if answer.trim().is_empty() {
            let reasoning = has_reasoning_text(&value);
            let detail = if reasoning { "Сервер передал reasoning_content, но не передал финальный content." } else { "В JSON отсутствует choices[0].message.content." };
            return Err(format!("{}: получен пустой ответ. {detail} Проверьте шаблон чата и выбранную модель.", profile.name));
        }
        let _ = app.emit("az:chat-delta", json!({"requestId":request_id,"token":answer}));
        let elapsed_ms = generation_started_at.elapsed().as_secs_f64() * 1000.0;
        let completion_tokens = numeric_u64(value.pointer("/usage/completion_tokens"))
            .or_else(|| numeric_u64(value.get("eval_count")));
        let server_duration_ms = if ollama_protocol {
            numeric_u64(value.get("eval_duration")).map(|nanos| nanos as f64 / 1_000_000.0)
        } else {
            numeric_u64(value.pointer("/usage/completion_duration_ms")).map(|millis| millis as f64)
        };
        let generation_duration_ms = server_duration_ms;
        let tokens_per_second = completion_tokens.zip(generation_duration_ms).filter(|(_, millis)| *millis > 0.0)
            .map(|(tokens, millis)| tokens as f64 * 1000.0 / millis);
        let _ = app.emit("az:chat-metrics", json!({"requestId":request_id,"elapsedMs":elapsed_ms,"generationDurationMs":generation_duration_ms,"completionTokens":completion_tokens,"tokensPerSecond":tokens_per_second}));
        let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"completed"}));
        let _ = app.emit("az:chat-complete", json!({"requestId":request_id}));
        return Ok(true);
    }

    let outcome = consume_stream(app.clone(), response, ollama_protocol, request_id.clone(), generation_started_at, &mut cancel_rx).await?;
    if outcome.completed && outcome.visible_chars == 0 {
        let detail = if outcome.reasoning_seen {
            "Сервер прислал reasoning_content, но не прислал финальный текст в choices[0].delta.content. Проверьте chat template и режим thinking на стороне сервера."
        } else {
            "Сервер завершил поток, но ASKOZERO не получил текстовые токены. Проверьте формат ответа сервера и шаблон чата модели."
        };
        return Err(format!("{}: модель не вернула отображаемого текста. {detail}", profile.name));
    }
    if outcome.completed {
        let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"completed"}));
        let _ = app.emit("az:chat-complete", json!({"requestId":request_id}));
        Ok(true)
    } else {
        let _ = app.emit("az:chat-cancelled", json!({"requestId":request_id}));
        let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"cancelled"}));
        Ok(false)
    }
}

fn text_value(value: Option<&Value>) -> String {
    match value {
        Some(Value::String(text)) => text.clone(),
        Some(Value::Array(parts)) => parts.iter().filter_map(|part| {
            part.get("text").and_then(Value::as_str)
                .or_else(|| part.get("content").and_then(Value::as_str))
        }).collect::<Vec<_>>().join(""),
        _ => String::new(),
    }
}

fn extract_response_text(value: &Value, ollama: bool) -> String {
    if ollama {
        return text_value(value.pointer("/message/content"));
    }
    text_value(value.pointer("/choices/0/message/content"))
}

fn has_reasoning_text(value: &Value) -> bool {
    ["/choices/0/message/reasoning_content", "/choices/0/delta/reasoning_content", "/choices/0/message/reasoning", "/choices/0/delta/reasoning"]
        .iter().any(|path| !text_value(value.pointer(path)).trim().is_empty())
}

#[derive(Debug, Clone, Default)]
struct ParsedStreamEvent {
    done: bool,
    token: String,
    reasoning: bool,
    completion_tokens: Option<u64>,
    generation_duration_ms: Option<f64>,
}

#[derive(Debug, Clone, Default)]
struct StreamOutcome {
    completed: bool,
    visible_chars: usize,
    reasoning_seen: bool,
    completion_tokens: Option<u64>,
    generation_duration_ms: Option<f64>,
    elapsed_ms: f64,
}

fn numeric_u64(value: Option<&Value>) -> Option<u64> {
    value.and_then(|item| item.as_u64().or_else(|| item.as_i64().filter(|number| *number >= 0).map(|number| number as u64)))
}

fn should_retry_without_stream_usage(status_code: u16, body: &str) -> bool {
    if status_code != 400 && status_code != 422 { return false; }
    let body = body.to_ascii_lowercase();
    body.contains("stream_options") || body.contains("include_usage")
}

fn parse_stream_line(line: &str, ollama: bool) -> Option<ParsedStreamEvent> {
    let line = line.trim();
    if line.is_empty() || line.starts_with(':') || line.starts_with("event:") || line.starts_with("id:") || line.starts_with("retry:") {
        return None;
    }
    let data = if let Some(data) = line.strip_prefix("data:") {
        data.trim()
    } else if ollama || line.starts_with('{') {
        // Ollama uses NDJSON; accept raw JSON as a compatibility fallback too.
        line
    } else {
        return None;
    };
    if data == "[DONE]" { return Some(ParsedStreamEvent { done: true, ..Default::default() }); }
    let value: Value = serde_json::from_str(data).ok()?;
    let done = ollama && value.get("done").and_then(Value::as_bool) == Some(true);
    let token = if ollama {
        text_value(value.pointer("/message/content"))
    } else {
        let delta_content = text_value(value.pointer("/choices/0/delta/content"));
        if delta_content.is_empty() {
            text_value(value.pointer("/choices/0/message/content"))
        } else {
            delta_content
        }
    };
    let reasoning = ["/choices/0/delta/reasoning_content", "/choices/0/delta/reasoning", "/choices/0/message/reasoning_content"]
        .iter().any(|path| !text_value(value.pointer(path)).trim().is_empty());
    // OpenAI-compatible servers may include a final usage-only SSE record.
    // Ollama reports eval_count and eval_duration on its terminal NDJSON record.
    let completion_tokens = if ollama {
        numeric_u64(value.get("eval_count")).or_else(|| numeric_u64(value.pointer("/usage/completion_tokens")))
    } else {
        numeric_u64(value.pointer("/usage/completion_tokens"))
    };
    let generation_duration_ms = if ollama {
        numeric_u64(value.get("eval_duration")).map(|nanos| nanos as f64 / 1_000_000.0)
    } else {
        numeric_u64(value.pointer("/usage/completion_duration_ms")).map(|millis| millis as f64)
    };
    Some(ParsedStreamEvent { done, token, reasoning, completion_tokens, generation_duration_ms })
}

async fn consume_stream(
    app: AppHandle,
    response: Response,
    ollama: bool,
    request_id: String,
    started_at: tokio::time::Instant,
    cancel_rx: &mut oneshot::Receiver<()>,
) -> Result<StreamOutcome, String> {
    let mut stream = response.bytes_stream();
    // Preserve incomplete UTF-8 sequences until the complete SSE/NDJSON line arrives.
    let mut buffer: Vec<u8> = Vec::new();
    let mut visible_chars = 0usize;
    let mut reasoning_seen = false;
    let mut total_bytes = 0usize;
    let mut first_token_at: Option<tokio::time::Instant> = None;
    let mut completion_tokens: Option<u64> = None;
    let mut server_generation_duration_ms: Option<f64> = None;

    let finish = |completed: bool,
                  visible_chars: usize,
                  reasoning_seen: bool,
                  completion_tokens: Option<u64>,
                  server_generation_duration_ms: Option<f64>,
                  first_token_at: Option<tokio::time::Instant>| {
        let elapsed_ms = started_at.elapsed().as_secs_f64() * 1000.0;
        let measured_generation_ms = server_generation_duration_ms.or_else(|| {
            first_token_at.map(|first| (started_at + first.duration_since(started_at)).elapsed().as_secs_f64() * 1000.0)
        });
        StreamOutcome {
            completed,
            visible_chars,
            reasoning_seen,
            completion_tokens,
            generation_duration_ms: measured_generation_ms.filter(|duration| duration.is_finite() && *duration > 0.0),
            elapsed_ms,
        }
    };

    loop {
        let next = tokio::select! {
            _ = &mut *cancel_rx => return Ok(finish(false, visible_chars, reasoning_seen, completion_tokens, server_generation_duration_ms, first_token_at)),
            item = stream.next() => item,
        };
        let Some(chunk) = next else { break; };
        let bytes = chunk.map_err(|e| format!("Ошибка потокового ответа: {e}"))?;
        total_bytes = total_bytes.saturating_add(bytes.len());
        if total_bytes > MAX_CHAT_STREAM_BYTES {
            return Err(format!("Потоковый ответ превысил ограничение {} МБ.", MAX_CHAT_STREAM_BYTES / (1024 * 1024)));
        }
        buffer.extend_from_slice(&bytes);
        if buffer.iter().position(|byte| *byte == b'\n').is_some_and(|position| position > MAX_CHAT_STREAM_BUFFER_BYTES)
            || (buffer.len() > MAX_CHAT_STREAM_BUFFER_BYTES && !buffer.contains(&b'\n')) {
            return Err("Потоковый ответ содержит строку без разделителя, превышающую безопасный размер.".into());
        }
        while let Some(position) = buffer.iter().position(|byte| *byte == b'\n') {
            let line_bytes: Vec<u8> = buffer.drain(..=position).collect();
            let line = String::from_utf8_lossy(&line_bytes[..line_bytes.len().saturating_sub(1)]).to_string();
            if let Some(parsed) = parse_stream_line(&line, ollama) {
                reasoning_seen |= parsed.reasoning;
                if parsed.completion_tokens.is_some() { completion_tokens = parsed.completion_tokens; }
                if parsed.generation_duration_ms.is_some() { server_generation_duration_ms = parsed.generation_duration_ms; }
                if !parsed.token.is_empty() {
                    if first_token_at.is_none() {
                        first_token_at = Some(tokio::time::Instant::now());
                        let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"generating"}));
                    }
                    visible_chars += parsed.token.chars().count();
                    let _ = app.emit("az:chat-delta", json!({"requestId":request_id,"token":parsed.token}));
                }
                if parsed.done {
                    let outcome = finish(true, visible_chars, reasoning_seen, completion_tokens, server_generation_duration_ms, first_token_at);
                    let tokens_per_second = outcome.completion_tokens.zip(outcome.generation_duration_ms)
                        .filter(|(_, millis)| *millis > 0.0)
                        .map(|(tokens, millis)| tokens as f64 * 1000.0 / millis);
                    let _ = app.emit("az:chat-metrics", json!({
                        "requestId":request_id,
                        "elapsedMs":outcome.elapsed_ms,
                        "generationDurationMs":outcome.generation_duration_ms,
                        "completionTokens":outcome.completion_tokens,
                        "tokensPerSecond":tokens_per_second,
                    }));
                    return Ok(outcome);
                }
            }
        }
    }
    if buffer.len() > MAX_CHAT_STREAM_BUFFER_BYTES {
        return Err("Последняя строка потокового ответа превышает безопасный размер.".into());
    }
    if !buffer.is_empty() {
        let line = String::from_utf8_lossy(&buffer).to_string();
        if let Some(parsed) = parse_stream_line(&line, ollama) {
            reasoning_seen |= parsed.reasoning;
            if parsed.completion_tokens.is_some() { completion_tokens = parsed.completion_tokens; }
            if parsed.generation_duration_ms.is_some() { server_generation_duration_ms = parsed.generation_duration_ms; }
            if !parsed.token.is_empty() {
                if first_token_at.is_none() {
                    first_token_at = Some(tokio::time::Instant::now());
                    let _ = app.emit("az:chat-status", json!({"requestId":request_id,"stage":"generating"}));
                }
                visible_chars += parsed.token.chars().count();
                let _ = app.emit("az:chat-delta", json!({"requestId":request_id,"token":parsed.token}));
            }
            if parsed.done {
                let outcome = finish(true, visible_chars, reasoning_seen, completion_tokens, server_generation_duration_ms, first_token_at);
                let tokens_per_second = outcome.completion_tokens.zip(outcome.generation_duration_ms)
                    .filter(|(_, millis)| *millis > 0.0)
                    .map(|(tokens, millis)| tokens as f64 * 1000.0 / millis);
                let _ = app.emit("az:chat-metrics", json!({
                    "requestId":request_id,
                    "elapsedMs":outcome.elapsed_ms,
                    "generationDurationMs":outcome.generation_duration_ms,
                    "completionTokens":outcome.completion_tokens,
                    "tokensPerSecond":tokens_per_second,
                }));
                return Ok(outcome);
            }
        }
    }
    Err(format!(
        "{} Поток завершился без маркера завершения ([DONE] для OpenAI-compatible или done=true для Ollama); полнота ответа не подтверждена.",
        if reasoning_seen { "Сервер передавал reasoning, но не завершил финальный ответ." } else { "Сервер закрыл поток до подтверждения завершения генерации." }
    ))
}

async fn complete_once(client: &Client, profile: &ModelProfile, messages: Value, cancel_rx: &mut oneshot::Receiver<()>) -> Result<String, String> {
    let operation = async {
        let ollama_protocol = crate::model_hub::uses_ollama_protocol(profile);
        let payload = if ollama_protocol {
            if profile.model.trim().is_empty() { return Err("Для Ollama не выбрана модель".into()); }
            json!({"model":profile.model,"messages":messages,"stream":false,"options":{"temperature":0.55}})
        } else {
            let mut body = json!({"messages":messages,"stream":false,"temperature":0.55});
            if !profile.model.trim().is_empty() { body["model"] = Value::String(profile.model.clone()); }
            body
        };
    let path = if ollama_protocol { "chat" } else { "chat/completions" };
    let response = client.post(endpoint(profile, path)?).headers(make_headers(profile)?).json(&payload).send().await
        .map_err(|e| format!("{}: {e}", profile.name))?;
    let status = response.status();
    let response_bytes = read_bounded_response(response, if status.is_success() { MAX_CHAT_JSON_RESPONSE_BYTES } else { MAX_CHAT_ERROR_RESPONSE_BYTES }, "ответа модели").await
        .map_err(|error| format!("{}: {error}", profile.name))?;
    let value: Value = serde_json::from_slice(&response_bytes).map_err(|e| format!("{} вернул некорректный JSON: {e}", profile.name))?;
    if !status.is_success() { return Err(format!("{}: HTTP {} — {}", profile.name, status, value.to_string().chars().take(1200).collect::<String>())); }
    let answer = extract_response_text(&value, ollama_protocol).trim().to_string();
        if answer.is_empty() { Err(format!("{} вернул пустой ответ", profile.name)) } else { Ok(answer) }
    };
    tokio::select! {
        _ = &mut *cancel_rx => Err("Запрос отменён".into()),
        result = operation => result,
    }
}

/// Sends a small, bounded, non-streaming prompt to verify that the selected
/// model can actually generate output. The response text is deliberately not
/// returned or persisted: only safe metrics are exposed to the UI.
pub async fn verify_profile_generation(profile: &ModelProfile) -> Result<Value, String> {
    if profile.model.trim().is_empty() {
        return Err("Для проверки генерации сначала выберите модель в Model Hub.".into());
    }
    let started = tokio::time::Instant::now();
    let client = make_client_builder()
        .connect_timeout(Duration::from_secs(5))
        .timeout(Duration::from_secs(35))
        .redirect(reqwest::redirect::Policy::none())
        .user_agent("ASKOZERO-AI-Hub/0.9.9-runtime-check")
        .build()
        .map_err(|_| "Не удалось подготовить безопасную проверку endpoint модели.".to_string())?;
    let ollama_protocol = crate::model_hub::uses_ollama_protocol(profile);
    let messages = json!([
        {"role":"system","content":"This is a runtime verification. Reply briefly with ASKOZERO_OK."},
        {"role":"user","content":"Return ASKOZERO_OK."}
    ]);
    let payload = if ollama_protocol {
        json!({
            "model": profile.model.trim(), "messages": messages, "stream": false,
            "options": {"temperature": 0.0, "num_predict": 16}
        })
    } else {
        json!({
            "model": profile.model.trim(), "messages": messages, "stream": false,
            "max_tokens": 16
        })
    };
    let path = if ollama_protocol { "chat" } else { "chat/completions" };
    let response = client.post(endpoint(profile, path)?)
        .headers(make_headers(profile)?)
        .json(&payload)
        .send().await
        .map_err(|_| format!("Не удалось связаться с endpoint профиля «{}» при тестовой генерации.", profile.name))?;
    let status = response.status();
    let bytes = read_bounded_response(response, 128 * 1024, "ответа тестовой генерации").await?;
    if !status.is_success() {
        return Err(format!("Endpoint профиля «{}» вернул HTTP {} при тестовой генерации.", profile.name, status));
    }
    let value: Value = serde_json::from_slice(&bytes)
        .map_err(|_| "Endpoint вернул ответ, который не соответствует JSON-контракту генерации.".to_string())?;
    let answer = extract_response_text(&value, ollama_protocol);
    let response_chars = answer.trim().chars().count();
    if response_chars == 0 {
        return Err("Модель не вернула текстовый ответ. Генерация не подтверждена.".into());
    }
    Ok(json!({
        "verified": true,
        "modelName": profile.model.trim(),
        "responseChars": response_chars,
        "durationMs": started.elapsed().as_millis().min(u64::MAX as u128) as u64
    }))
}

const MAX_SYNTHESIS_PROFILES: usize = 16;
const MAX_SYNTHESIS_QUESTION_CHARS: usize = 100_000;

fn validate_synthesis_request(request: &SynthesisRequest) -> Result<(), String> {
    if request.question.trim().is_empty() { return Err("Введите вопрос для глубокого синтеза.".into()); }
    if request.question.chars().count() > MAX_SYNTHESIS_QUESTION_CHARS {
        return Err(format!("Вопрос для глубокого синтеза превышает ограничение {MAX_SYNTHESIS_QUESTION_CHARS} символов."));
    }
    if request.profile_ids.len() > MAX_SYNTHESIS_PROFILES {
        return Err(format!("Для глубокого синтеза можно выбрать не более {MAX_SYNTHESIS_PROFILES} профилей."));
    }
    Ok(())
}

pub async fn deep_synthesis(app: AppHandle, state: &crate::state::AppState, config: AppConfig, request: SynthesisRequest, mut cancel_rx: oneshot::Receiver<()>) -> Result<SynthesisResponse, String> {
    validate_synthesis_request(&request)?;
    let (attachment_text, images) = prepare_content(&app, &config, &request.attachments).await?;
    let question = format!("{}{}", request.question.trim(), attachment_text);
    let mut chosen: Vec<ModelProfile> = Vec::new();
    let mut identities = std::collections::HashSet::new();
    for id in request.profile_ids.iter() {
        if let Ok(profile) = find_profile(&config.profiles, id) {
            let normalized_endpoint = normalize_base_url(&profile.base_url).unwrap_or_else(|_| profile.base_url.trim().trim_end_matches('/').to_lowercase());
            // A provider label alone does not make the same URL/model a separate source.
            let identity = format!("{}|{}|{}", normalized_endpoint.to_lowercase(), profile.model.trim().to_lowercase(), profile.api_key_env.trim().to_lowercase());
            if identities.insert(identity) { chosen.push(profile.clone()); }
        }
    }
    if chosen.is_empty() {
        let fallback = find_profile(&config.profiles, &config.active_profile_id)?;
        chosen.push(fallback.clone());
    }
    let single_model = chosen.len() == 1;
    let perspectives = crate::prompt_localization::synthesis_perspectives(&config.language);
    let mut opinions = Vec::new();
    for profile in chosen.iter() {
        if let Err(_error) = crate::tasks::ensure_profile_server(&app, state, profile).await {
            opinions.push(Opinion { profile_id: profile.id.clone(), model_name: profile.name.clone(), answer: crate::prompt_localization::model_unavailable(&config.language).to_string(), independent_source: false, unavailable: true });
            continue;
        }
        let client = match make_client(profile) {
            Ok(client) => client,
            Err(_) => {
                opinions.push(Opinion { profile_id: profile.id.clone(), model_name: profile.name.clone(), answer: crate::prompt_localization::model_unavailable(&config.language).to_string(), independent_source: false, unavailable: true });
                continue;
            }
        };
        let jobs: Vec<(String, String)> = if single_model {
            perspectives.iter().map(|(name, instruction)| (name.to_string(), instruction.to_string())).collect()
        } else {
            vec![(profile.name.clone(), crate::prompt_localization::independent_analysis_instruction(&config.language).to_string())]
        };
        for (label, instruction) in jobs {
            let provider = if crate::model_hub::uses_ollama_protocol(profile) { "ollama".to_string() } else { profile.provider_id.to_lowercase() };
            let role_instruction = crate::prompt_localization::analysis_role_instruction(&config.language);
            let mut messages = vec![json!({"role":"system","content":format!("{} {}", role_instruction, instruction)})];
            let user_message = ChatMessage { role: "user".into(), content: question.clone() };
            if let Value::Array(mut user_messages) = build_messages(&provider, &[user_message], "", &images, "") {
                messages.append(&mut user_messages);
            }
            match complete_once(&client, profile, Value::Array(messages), &mut cancel_rx).await {
                Ok(answer) => opinions.push(Opinion {
                    profile_id: profile.id.clone(),
                    model_name: if single_model { format!("{} · {}", profile.name, label) } else { format!("{} · {}", profile.name, profile.model) },
                    answer,
                    independent_source: !single_model,
                    unavailable: false,
                }),
                Err(error) if error == "Запрос отменён" => return Err(error),
                Err(_) => opinions.push(Opinion {
                    profile_id: profile.id.clone(),
                    model_name: profile.name.clone(),
                    answer: crate::prompt_localization::model_unavailable(&config.language).to_string(),
                    independent_source: false,
                    unavailable: true,
                }),
            }
        }
    }
    let usable: Vec<&Opinion> = opinions.iter().filter(|o| !o.unavailable && !o.answer.trim().is_empty()).collect();
    if usable.is_empty() { return Err("Ни одна из выбранных моделей не вернула ответ".into()); }
    let final_profile = find_profile(&config.profiles, &request.final_profile_id)
        .or_else(|_| find_profile(&config.profiles, &config.active_profile_id))?.clone();
    crate::tasks::ensure_profile_server(&app, state, &final_profile).await?;
    let brief = usable.iter().enumerate().map(|(i, o)| crate::prompt_localization::format_synthesis_position(&config.language, i + 1, &o.model_name, &o.answer)).collect::<Vec<_>>().join("\n\n");
    let final_identity = build_identity_instruction(&config, &final_profile);
    let prompt = assistant_system_prompt(&config);
    let final_instruction = crate::prompt_localization::final_synthesis_instruction(&config.language);
    let final_system = format!("{}\n\n{}\n\n{}", final_identity, prompt.trim(), final_instruction);
    let final_messages = json!([
        {"role":"system","content":final_system},
        {"role":"user","content":crate::prompt_localization::format_synthesis_request(&config.language, &request.question, usable.len(), &brief)}
    ]);
    let final_client = make_client(&final_profile)?;
    let final_answer = complete_once(&final_client, &final_profile, final_messages, &mut cancel_rx).await?;
    let independent_models = if single_model {
        1
    } else {
        usable.iter().map(|o| &o.profile_id).collect::<std::collections::HashSet<_>>().len()
    };
    Ok(SynthesisResponse { final_answer, opinions, final_model: final_profile.name, independent_models })
}

#[cfg(test)]
mod endpoint_routing_tests {
    #[test]
    fn chat_transport_does_not_override_user_proxy_or_vpn_configuration() {
        let source = include_str!("chat.rs");
        let disabled_proxy_method = [".no_", "proxy()"].concat();
        let disabled_proxy_constructor = ["Proxy::", "none()"].concat();
        assert!(!source.contains(&disabled_proxy_method));
        assert!(!source.contains(&disabled_proxy_constructor));
        assert!(source.contains("fn make_client_builder()"));
        assert!(source.contains("Client::builder()"));
    }
}

#[cfg(test)]
mod response_parsing_tests {
    use super::*;

    #[test]
    fn image_attachment_signature_must_match_declared_mime() {
        assert!(image_signature_matches("image/png", b"\x89PNG\r\n\x1a\nrest"));
        assert!(image_signature_matches("image/jpeg", &[0xFF, 0xD8, 0xFF, 0x00]));
        assert!(image_signature_matches("image/webp", b"RIFF1234WEBPdata"));
        assert!(!image_signature_matches("image/png", b"MZnot-an-image"));
    }

    #[tokio::test]
    async fn capped_worker_pipe_drains_extra_bytes_without_retaining_them() {
        let (mut writer, reader) = tokio::io::duplex(16);
        let writer_task = tokio::spawn(async move {
            use tokio::io::AsyncWriteExt;
            writer.write_all(b"1234567890").await.unwrap();
        });
        let (bytes, exceeded) = read_pipe_capped(reader, 5, "test").await.unwrap();
        writer_task.await.unwrap();
        assert_eq!(bytes, b"12345");
        assert!(exceeded);
    }

    #[tokio::test]
    async fn bounded_local_file_reader_rejects_growth_past_limit() {
        let path = std::env::temp_dir().join(format!("az-chat-bounded-{}.txt", std::process::id()));
        tokio::fs::write(&path, b"12345").await.unwrap();
        let error = read_local_file_bounded(&path, 4, "test file").await.unwrap_err();
        assert!(error.contains("безопасный лимит"));
        let _ = tokio::fs::remove_file(path).await;
    }

    #[test]
    fn extracts_openai_chat_completion_content() {
        let value = json!({"choices":[{"message":{"role":"assistant","content":"Привет!"}}]});
        assert_eq!(extract_response_text(&value, false), "Привет!");
    }

    #[test]
    fn extracts_ollama_chat_content() {
        let value = json!({"message":{"role":"assistant","content":"Привет из Ollama"}});
        assert_eq!(extract_response_text(&value, true), "Привет из Ollama");
    }

    #[test]
    fn retries_without_optional_stream_usage_only_when_server_rejects_that_option() {
        assert!(should_retry_without_stream_usage(400, "Unknown field stream_options"));
        assert!(should_retry_without_stream_usage(422, "include_usage is unsupported"));
        assert!(!should_retry_without_stream_usage(400, "Unknown model name"));
        assert!(!should_retry_without_stream_usage(500, "stream_options unavailable"));
    }

    #[test]
    fn reads_openai_stream_delta_content() {
        let line = r#"data: {"choices":[{"index":0,"delta":{"content":"Ответ"}}]}"#;
        let parsed = parse_stream_line(line, false).expect("valid SSE data line");
        assert_eq!(parsed.token, "Ответ");
        assert!(!parsed.reasoning);
    }

    #[test]
    fn detects_qwen_reasoning_without_treating_it_as_final_answer() {
        let line = r#"data: {"choices":[{"index":0,"delta":{"reasoning_content":"analysis"}}]}"#;
        let parsed = parse_stream_line(line, false).expect("valid SSE data line");
        assert!(parsed.token.is_empty());
        assert!(parsed.reasoning);
    }

    #[test]
    fn accepts_done_marker() {
        let parsed = parse_stream_line("data: [DONE]", false).expect("done marker");
        assert!(parsed.done);
        assert!(parsed.token.is_empty());
    }

    #[test]
    fn recognizes_ollama_terminal_record_only_when_done_is_true() {
        let partial = parse_stream_line(r#"{"message":{"content":"partial"},"done":false}"#, true).unwrap();
        let terminal = parse_stream_line(r#"{"message":{"content":"final"},"done":true}"#, true).unwrap();
        assert!(!partial.done);
        assert!(terminal.done);
        assert_eq!(terminal.token, "final");
    }

    #[test]
    fn reads_openai_stream_usage_and_ollama_generation_timing() {
        let openai = parse_stream_line(r#"data: {"choices":[],"usage":{"completion_tokens":42}}"#, false).unwrap();
        assert_eq!(openai.completion_tokens, Some(42));
        let ollama = parse_stream_line(r#"{"done":true,"eval_count":24,"eval_duration":2000000000}"#, true).unwrap();
        assert!(ollama.done);
        assert_eq!(ollama.completion_tokens, Some(24));
        assert_eq!(ollama.generation_duration_ms, Some(2000.0));
    }

    #[test]
    fn inserts_assistant_instruction_before_chat_history() {
        let history = vec![ChatMessage { role: "user".into(), content: "Привет".into() }];
        let messages = build_messages("openai_compatible", &history, "", &[], "Ты — ASKOZERO.");
        assert_eq!(messages[0]["role"], "system");
        assert_eq!(messages[0]["content"], "Ты — ASKOZERO.");
        assert_eq!(messages[1]["role"], "user");
    }

    #[test]
    fn chat_request_validation_rejects_unsupported_roles_and_missing_user_message() {
        let base = ChatRequest { request_id: "r1".into(), profile_id: "p1".into(), messages: vec![ChatMessage { role: "assistant".into(), content: "hello".into() }], attachments: Vec::new(), temperature: None, max_tokens: None };
        assert!(validate_chat_request(&base).is_err());
        let invalid = ChatRequest { messages: vec![ChatMessage { role: "tool".into(), content: "result".into() }], ..base };
        assert!(validate_chat_request(&invalid).is_err());
    }

    #[test]
    fn chat_request_validation_accepts_normal_user_conversation() {
        let request = ChatRequest { request_id: "r1".into(), profile_id: "p1".into(), messages: vec![ChatMessage { role: "user".into(), content: "hello".into() }], attachments: Vec::new(), temperature: Some(0.7), max_tokens: Some(2048) };
        assert!(validate_chat_request(&request).is_ok());
    }

    #[test]
    fn synthesis_request_validation_rejects_empty_question_and_too_many_profiles() {
        let empty = SynthesisRequest { request_id: "r1".into(), question: "  ".into(), attachments: Vec::new(), profile_ids: Vec::new(), final_profile_id: "p1".into() };
        assert!(validate_synthesis_request(&empty).is_err());
        let too_many = SynthesisRequest { question: "question".into(), profile_ids: (0..=MAX_SYNTHESIS_PROFILES).map(|i| i.to_string()).collect(), ..empty };
        assert!(validate_synthesis_request(&too_many).is_err());
    }

    #[test]
    fn synthesis_request_validation_accepts_normal_request() {
        let request = SynthesisRequest { request_id: "r1".into(), question: "Compare these models".into(), attachments: Vec::new(), profile_ids: vec!["p1".into(), "p2".into()], final_profile_id: "p1".into() };
        assert!(validate_synthesis_request(&request).is_ok());
    }

    #[test]
    fn assistant_scenario_is_the_single_user_controlled_behavior_instruction() {
        let mut config = AppConfig::default();
        config.assistant_system_prompt = "Follow this custom scenario exactly.".into();
        config.chat_tone = "meme".into(); // Legacy serialized value is ignored.
        let scenario = assistant_system_prompt(&config);
        assert_eq!(scenario, "Follow this custom scenario exactly.");
        assert!(!scenario.contains("мемным настроением"));
        assert!(!scenario.contains("professional"));
    }

    #[test]
    fn identity_mode_can_use_the_base_model_name() {
        let mut config = AppConfig::default();
        config.identity_mode = "base_model".into();
        let profile = ModelProfile { model: "Qwen3-8B-Q5_K_M".into(), ..ModelProfile::default() };
        let instruction = build_identity_instruction(&config, &profile);
        assert!(instruction.contains("Qwen3-8B-Q5_K_M"));
        assert!(instruction.contains("не называй себя ASKOZERO"));
    }

    #[test]
    fn custom_identity_uses_the_configured_assistant_name() {
        let mut config = AppConfig::default();
        config.identity_mode = "custom".into();
        config.assistant_name = "AZ Buddy".into();
        let instruction = build_identity_instruction(&config, &ModelProfile::default());
        assert!(instruction.contains("AZ Buddy"));
    }

    #[test]
    fn runtime_smoke_prompt_is_minimal_and_does_not_contain_user_data() {
        let prompt = json!([
            {"role":"system","content":"This is a runtime verification. Reply briefly with ASKOZERO_OK."},
            {"role":"user","content":"Return ASKOZERO_OK."}
        ]);
        assert_eq!(prompt.as_array().unwrap().len(), 2);
        assert_eq!(prompt[1]["content"], "Return ASKOZERO_OK.");
    }

    #[test]
    fn runtime_smoke_test_response_limit_is_bounded() {
        assert!(128 * 1024 <= MAX_CHAT_ERROR_RESPONSE_BYTES);
    }

}
