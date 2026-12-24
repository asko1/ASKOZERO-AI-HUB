use crate::config::{ModelInfo, ModelProfile};
use reqwest::header::{HeaderMap, HeaderValue, AUTHORIZATION, CONTENT_TYPE};
use futures_util::StreamExt;
use serde_json::Value;
use std::{collections::BTreeMap, io::Read};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

/// Providers accepted by the Model Hub. Protocol adapters are shared by all
/// compatible model IDs; a new model name does not require a new adapter.
pub const SUPPORTED_PROVIDER_IDS: &[&str] = &[
    "llama_cpp", "ollama", "openai_compatible", "lm_studio", "vllm",
];

pub fn uses_ollama_protocol(profile: &ModelProfile) -> bool {
    match profile.api_protocol.trim().to_ascii_lowercase().as_str() {
        "ollama_native" => true,
        "openai_compatible" => false,
        _ => profile.provider_id.eq_ignore_ascii_case("ollama"),
    }
}

pub fn normalize_base_url(raw: &str) -> Result<String, String> {
    let input = raw.trim().trim_end_matches('/');
    let parsed = url::Url::parse(input).map_err(|_| "Укажите корректный URL с http:// или https://".to_string())?;
    if !matches!(parsed.scheme(), "http" | "https") || parsed.host_str().is_none() {
        return Err("Поддерживаются только HTTP/HTTPS endpoint'ы".into());
    }
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err("Не указывайте логин и пароль непосредственно в URL. Используйте защищённую переменную среды для API-ключа.".into());
    }
    if parsed.query().is_some() || parsed.fragment().is_some() {
        return Err("URL endpoint не должен содержать query-параметры или fragment. Секреты задавайте через переменные среды.".into());
    }
    let mut url = parsed;
    if url.path().trim_end_matches('/').ends_with("/v1") {
        let clean = url.path().trim_end_matches('/').trim_end_matches("/v1").to_string();
        url.set_path(&clean);
    }
    Ok(url.as_str().trim_end_matches('/').to_string())
}

/// Parse only protocol-conforming model-list payloads. An HTTP 200 response with
/// an unrelated JSON object must never be shown as an empty, healthy model server.
const MODEL_LIST_RESPONSE_MAX_BYTES: usize = 4 * 1024 * 1024;

fn parse_model_rows(body: &Value, ollama: bool) -> Result<Vec<Value>, String> {
    let field = if ollama { "models" } else { "data" };
    let rows = body.get(field).and_then(Value::as_array)
        .ok_or_else(|| format!("Ответ сервера не соответствует формату: ожидался массив `{field}`."))?;
    if rows.len() > 10_000 {
        return Err("Сервер вернул необычно большой список моделей (более 10 000 записей).".into());
    }
    let valid: Vec<Value> = rows.iter().filter(|row| {
        row.get("id").or_else(|| row.get("name"))
            .and_then(Value::as_str).is_some_and(|id| !id.trim().is_empty())
    }).cloned().collect();
    if !rows.is_empty() && valid.is_empty() {
        return Err(format!("Сервер вернул массив `{field}`, но ни одна запись не содержит корректного id/name."));
    }
    Ok(valid)
}

pub(crate) async fn read_bounded_response_body(response: reqwest::Response, max_bytes: usize) -> Result<Vec<u8>, String> {
    if response.content_length().is_some_and(|length| length > max_bytes as u64) {
        return Err(format!("Ответ сервера превышает ограничение {} МБ.", max_bytes / (1024 * 1024)));
    }
    let mut stream = response.bytes_stream();
    let mut output = Vec::new();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(|error| format!("Не удалось прочитать ответ сервера: {error}"))?;
        if output.len().saturating_add(chunk.len()) > max_bytes {
            return Err(format!("Ответ сервера превысил ограничение {} МБ.", max_bytes / (1024 * 1024)));
        }
        output.extend_from_slice(&chunk);
    }
    Ok(output)
}

fn headers_for(profile: &ModelProfile) -> Result<HeaderMap, String> {
    let mut headers = HeaderMap::new();
    headers.insert(CONTENT_TYPE, HeaderValue::from_static("application/json"));
    if !profile.api_key_env.trim().is_empty() {
        let secret = std::env::var(profile.api_key_env.trim()).map_err(|_| {
            format!("Не задана переменная среды с API-ключом: {}", profile.api_key_env.trim())
        })?;
        if secret.trim().is_empty() {
            return Err(format!("Переменная среды {} пуста", profile.api_key_env.trim()));
        }
        let value = HeaderValue::from_str(&format!("Bearer {}", secret.trim()))
            .map_err(|_| "API-ключ содержит недопустимые символы".to_string())?;
        headers.insert(AUTHORIZATION, value);
    }
    Ok(headers)
}

pub async fn discover_models(profile: &ModelProfile) -> Result<Vec<ModelInfo>, String> {
    discover_models_with_timeout(profile, Duration::from_secs(3), Duration::from_secs(10)).await
}

/// Shared strict endpoint probe. Runtime startup can use shorter bounded
/// timeouts without weakening the response-schema validation used by Model Hub.
pub async fn discover_models_with_timeout(
    profile: &ModelProfile,
    connect_timeout: Duration,
    request_timeout: Duration,
) -> Result<Vec<ModelInfo>, String> {
    crate::validate_remote_http("endpoint модели", &profile.base_url, profile.allow_insecure_http)?;
    let base_url = normalize_base_url(&profile.base_url)?;
    // Keep Reqwest's default proxy resolution. ASKOZERO does not select,
    // bypass, or replace the network route configured by the user or system.
    // Redirects remain disabled for this credential-bearing probe path.
    let client = reqwest::Client::builder()
        .connect_timeout(connect_timeout)
        .timeout(request_timeout)
        .redirect(reqwest::redirect::Policy::none())
        .build()
        .map_err(|e| e.to_string())?;
    let headers = headers_for(profile)?;
    let url = if uses_ollama_protocol(profile) {
        format!("{}/api/tags", base_url)
    } else {
        format!("{}/v1/models", base_url)
    };
    let response = client.get(url).headers(headers).send().await.map_err(|e| {
        format!("{} недоступен: {}", profile.name, e)
    })?;
    let status = response.status();
    let raw_bytes = read_bounded_response_body(response, MODEL_LIST_RESPONSE_MAX_BYTES).await
        .map_err(|error| format!("{}: {error}", profile.name))?;
    let raw = String::from_utf8_lossy(&raw_bytes);
    if !status.is_success() {
        return Err(format!("{} вернул HTTP {}: {}", profile.name, status, raw.chars().take(600).collect::<String>()));
    }
    let body: Value = serde_json::from_slice(&raw_bytes).map_err(|e| {
        format!("{} вернул HTTP {} и некорректный JSON: {} · {}", profile.name, status, e, raw.chars().take(400).collect::<String>())
    })?;
    let rows = parse_model_rows(&body, uses_ollama_protocol(profile))
        .map_err(|error| format!("{}: {error}", profile.name))?;
    let models = rows.into_iter().filter_map(|row| {
        let id = row.get("id").or_else(|| row.get("name"))?.as_str()?.to_string();
        let details = row.get("details").map(|v| v.to_string());
        Some(ModelInfo {
            name: id.clone(),
            id,
            provider_id: profile.provider_id.clone(),
            profile_id: profile.id.clone(),
            details,
        })
    }).collect();
    Ok(models)
}

/// Native public model-catalog adapter. Network failures fall back to a bounded,
/// versioned local cache and a small built-in index. Stale cache data is explicitly
/// labelled; a cache hit is never represented as a live catalogue response.
const CATALOG_CACHE_MAX_BYTES: u64 = 8 * 1024 * 1024;
const CATALOG_RESPONSE_MAX_BYTES: usize = 16 * 1024 * 1024;
const CATALOG_CACHE_MAX_ENTRIES: usize = 40;
const CATALOG_CACHE_FRESH_SECONDS: u64 = 14 * 24 * 60 * 60;
const CATALOG_CACHE_RETENTION_SECONDS: u64 = 45 * 24 * 60 * 60;

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct CachedCatalogEntry {
    fetched_at_unix: u64,
    rows: Vec<Value>,
}

fn unix_now() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs()
}

fn read_catalog_cache_file(cache_file: &std::path::Path) -> Option<Vec<u8>> {
    let file = std::fs::File::open(cache_file).ok()?;
    let mut bytes = Vec::with_capacity(64 * 1024);
    file.take(CATALOG_CACHE_MAX_BYTES + 1).read_to_end(&mut bytes).ok()?;
    if bytes.len() as u64 > CATALOG_CACHE_MAX_BYTES { return None; }
    Some(bytes)
}

fn catalog_cache_file_is_valid(cache_file: &std::path::Path) -> bool {
    let Some(bytes) = read_catalog_cache_file(cache_file) else { return false; };
    let Ok(root) = serde_json::from_slice::<Value>(&bytes) else { return false; };
    let Some(entries) = root.as_object() else { return false; };

    // Both the legacy array-only entry and the current versioned object are
    // valid cache records. Match the same row-count bound used by the reader.
    entries.values().all(|entry| {
        let rows = entry.as_array().or_else(|| entry.get("rows").and_then(Value::as_array));
        rows.is_some_and(|rows| rows.len() <= 200)
    })
}

fn read_catalog_cache(cache_file: &std::path::Path, key: &str) -> Option<(Vec<Value>, bool)> {
    let bytes = read_catalog_cache_file(cache_file)?;
    let root: Value = serde_json::from_slice(&bytes).ok()?;
    let row = root.as_object()?.get(key)?;

    // Accept the previous array-only cache format during migration. It is
    // treated as stale so the UI cannot mistake legacy entries for fresh data.
    let (rows, fetched_at) = if let Some(rows) = row.as_array() {
        (rows.clone(), 0)
    } else {
        let object = row.as_object()?;
        let rows = object.get("rows")?.as_array()?.clone();
        let fetched_at = object.get("fetchedAtUnix").and_then(Value::as_u64).unwrap_or(0);
        (rows, fetched_at)
    };
    if rows.len() > 200 { return None; }
    let now = unix_now();
    let stale = fetched_at == 0
        || fetched_at > now.saturating_add(300)
        || now.saturating_sub(fetched_at) > CATALOG_CACHE_FRESH_SECONDS;
    Some((rows, stale))
}

fn write_catalog_cache(cache_file: &std::path::Path, key: &str, rows: &[Value]) {
    let mut entries: BTreeMap<String, CachedCatalogEntry> = read_catalog_cache_file(cache_file)
        .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
        .and_then(|value| value.as_object().cloned())
        .map(|object| object.into_iter().filter_map(|(name, value)| {
            let object = value.as_object()?;
            let rows = object.get("rows")?.as_array()?.clone();
            if rows.len() > 200 { return None; }
            Some((name, CachedCatalogEntry {
                fetched_at_unix: object.get("fetchedAtUnix").and_then(Value::as_u64).unwrap_or(0),
                rows,
            }))
        }).collect())
        .unwrap_or_default();

    let now = unix_now();
    entries.retain(|_, entry| {
        entry.fetched_at_unix > 0
            && entry.fetched_at_unix <= now.saturating_add(300)
            && now.saturating_sub(entry.fetched_at_unix) <= CATALOG_CACHE_RETENTION_SECONDS
    });
    entries.insert(key.to_string(), CachedCatalogEntry { fetched_at_unix: now, rows: rows.to_vec() });
    while entries.len() > CATALOG_CACHE_MAX_ENTRIES {
        let oldest = entries.iter().min_by_key(|(_, entry)| entry.fetched_at_unix).map(|(key, _)| key.clone());
        if let Some(oldest) = oldest { entries.remove(&oldest); } else { break; }
    }

    let Ok(value) = serde_json::to_value(entries) else { return; };
    // Match the atomic writer's pretty-printed serialization exactly so a
    // payload cannot pass this preflight and then fail its stricter byte cap.
    let Ok(bytes) = serde_json::to_vec_pretty(&value) else { return; };
    if bytes.len() as u64 > CATALOG_CACHE_MAX_BYTES { return; }

    // Preserve a .bak only when the previous cache is structurally valid.
    // Cache persistence is best-effort: a disk error must not fail a successful
    // online catalogue response.
    let previous_is_valid = catalog_cache_file_is_valid(cache_file);
    let _ = crate::write_json_atomic(
        cache_file,
        &value,
        CATALOG_CACHE_MAX_BYTES as usize,
        previous_is_valid,
    );
}

pub async fn search_public_model_catalog(query: &str, limit: usize, cache_file: &std::path::Path) -> Result<Vec<Value>, String> {
    let query = query.trim();
    if query.chars().count() < 2 { return Err("Введите не менее двух символов для поиска модели".into()); }
    if query.chars().count() > 120 { return Err("Поисковый запрос слишком длинный".into()); }
    let limit = limit.clamp(1, 30);
    let cache_key = query.to_lowercase();
    let cached = read_catalog_cache(cache_file, &cache_key);

    let endpoint = std::env::var("HF_ENDPOINT").unwrap_or_else(|_| "https://huggingface.co".to_string());
    let endpoint = endpoint.trim_end_matches('/');
    let mut last_error = String::new();
    let mut rows: Option<Vec<Value>> = None;

    match url::Url::parse(endpoint) {
        Ok(parsed) if parsed.scheme() == "https"
            && parsed.host_str().is_some()
            && parsed.username().is_empty()
            && parsed.password().is_none()
            && parsed.query().is_none()
            && parsed.fragment().is_none() => {
            let api_url = if endpoint == "https://huggingface.co" {
                "https://huggingface.co/api/models".to_string()
            } else {
                format!("{endpoint}/api/models")
            };
            let limit_text = limit.to_string();
            match url::Url::parse_with_params(
                &api_url,
                &[
                    ("search", query), ("sort", "downloads"), ("direction", "-1"),
                    ("limit", limit_text.as_str()), ("expand[]", "siblings"), ("expand[]", "safetensors"),
                ],
            ) {
                Ok(url) => {
                    match reqwest::Client::builder()
                        .connect_timeout(Duration::from_secs(5))
                        .timeout(Duration::from_secs(12))
                        .user_agent("ASKOZERO-Model-Intelligence/0.9.9")
                        .pool_idle_timeout(Duration::from_secs(15))
                        // The public catalogue endpoint is expected to serve the
                        // JSON API directly; redirects are reported, not followed.
                        .redirect(reqwest::redirect::Policy::none())
                        .build() {
                        Ok(client) => {
                            for attempt in 0..2 {
                                match client.get(url.clone()).header(reqwest::header::ACCEPT, "application/json").send().await {
                                    Ok(response) if response.status().is_success() => {
                                        match read_bounded_response_body(response, CATALOG_RESPONSE_MAX_BYTES).await {
                                            Ok(body) => match serde_json::from_slice::<Vec<Value>>(&body) {
                                                Ok(data) if data.len() <= 200 => { rows = Some(data); break; }
                                                Ok(_) => last_error = "Hugging Face вернул более 200 моделей, ответ отклонён как некорректный".into(),
                                                Err(error) => last_error = format!("Некорректный ответ Hugging Face: {error}"),
                                            },
                                            Err(error) => last_error = error,
                                        }
                                    },
                                    Ok(response) => last_error = format!("Hugging Face вернул HTTP {}", response.status()),
                                    Err(error) => last_error = format!("Ошибка соединения с Hugging Face: {error}"),
                                }
                                if attempt < 1 { tokio::time::sleep(Duration::from_millis(500)).await; }
                            }
                        }
                        Err(error) => last_error = format!("Не удалось создать сетевой клиент каталога: {error}"),
                    }
                }
                Err(error) => last_error = format!("Не удалось сформировать запрос каталога: {error}"),
            }
        }
        Ok(_) => last_error = "HF_ENDPOINT должен быть HTTPS URL без учётных данных, query и fragment".into(),
        Err(error) => last_error = format!("Некорректный HF_ENDPOINT: {error}"),
    }

    let (source_rows, source_label) = if let Some(data) = rows {
        write_catalog_cache(cache_file, &cache_key, &data);
        (data, "Hugging Face Hub")
    } else if let Some((data, stale)) = cached {
        (data, if stale { "Локальный кэш (офлайн, данные устарели)" } else { "Локальный кэш (офлайн)" })
    } else {
        return Err(format!("Каталог моделей временно недоступен. Проверьте подключение и повторите поиск. Подробности: {last_error}"));
    };

    Ok(source_rows.into_iter().take(limit).filter_map(|row| {
        let id = row.get("id")?.as_str()?.to_string();
        let files = row.get("siblings").and_then(Value::as_array)
            .map(|items| items.iter().filter_map(|f| f.get("rfilename").and_then(Value::as_str).map(str::to_string)).take(80).collect::<Vec<_>>())
            .unwrap_or_default();
        let params = row.get("safetensors").and_then(|v| v.get("parameters")).cloned().unwrap_or(Value::Null);
        Some(serde_json::json!({
            "id": id, "name": id,
            "downloads": row.get("downloads").cloned().unwrap_or(Value::Null),
            "likes": row.get("likes").cloned().unwrap_or(Value::Null),
            "pipelineTag": row.get("pipeline_tag").cloned().unwrap_or(Value::Null),
            "library": row.get("library_name").cloned().unwrap_or(Value::Null),
            "gated": row.get("gated").cloned().unwrap_or(Value::Bool(false)),
            "lastModified": row.get("lastModified").or_else(|| row.get("last_modified")).cloned().unwrap_or(Value::Null),
            "tags": row.get("tags").cloned().unwrap_or(Value::Array(Vec::new())),
            "parameters": params, "files": files,
            "source": source_label, "url": format!("https://huggingface.co/{id}")
        }))
    }).collect())
}

pub fn find_profile<'a>(profiles: &'a [ModelProfile], id: &str) -> Result<&'a ModelProfile, String> {
    profiles.iter().find(|p| p.id == id && p.enabled)
        .ok_or_else(|| format!("Активный профиль модели не найден: {}", id))
}


#[cfg(test)]
mod model_hub_tests {
    use super::*;

    #[test]
    fn normalizes_openai_base_urls_without_losing_proxy_prefixes() {
        assert_eq!(normalize_base_url("http://127.0.0.1:1234/v1").unwrap(), "http://127.0.0.1:1234");
        assert_eq!(normalize_base_url("http://127.0.0.1:9931").unwrap(), "http://127.0.0.1:9931");
        assert_eq!(normalize_base_url("https://example.test/proxy/v1/").unwrap(), "https://example.test/proxy");
        assert_eq!(normalize_base_url("http://localhost:11434").unwrap(), "http://localhost:11434");
    }


    #[tokio::test]
    async fn unavailable_localhost_9931_endpoint_returns_a_recoverable_error() {
        let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("reserve an ephemeral loopback port");
        let port = listener.local_addr().expect("read reserved address").port();
        drop(listener);

        let profile = ModelProfile {
            id: "local-test".into(),
            name: "Local llama.cpp test".into(),
            provider_id: "llama_cpp".into(),
            api_protocol: "openai_compatible".into(),
            base_url: format!("http://127.0.0.1:{port}"),
            ..ModelProfile::default()
        };

        let result = discover_models_with_timeout(
            &profile, Duration::from_millis(250), Duration::from_millis(500),
        ).await;
        assert!(result.is_err(), "an unavailable local endpoint must return an error, not panic");
    }

    #[test]
    fn rejects_non_http_urls() {
        assert!(normalize_base_url("file:///tmp/model").is_err());
        assert!(normalize_base_url("ftp://example.test/models").is_err());
        assert!(normalize_base_url("not a url").is_err());
    }

    #[test]
    fn rejects_credentials_query_and_fragment_in_model_endpoint_urls() {
        assert!(normalize_base_url("https://user:pass@example.test/v1").is_err());
        assert!(normalize_base_url("https://example.test/v1?token=secret").is_err());
        assert!(normalize_base_url("https://example.test/v1#fragment").is_err());
    }

    #[test]
    fn model_list_parser_rejects_unexpected_or_malformed_payloads() {
        assert!(parse_model_rows(&serde_json::json!({"object":"list"}), false).is_err());
        assert!(parse_model_rows(&serde_json::json!({"models":[{"name":""}]}), true).is_err());
        assert_eq!(parse_model_rows(&serde_json::json!({"data":[{"id":"model-a"}]}), false).unwrap().len(), 1);
        assert_eq!(parse_model_rows(&serde_json::json!({"models":[{"name":"model-b"}]}), true).unwrap().len(), 1);
        assert!(parse_model_rows(&serde_json::json!({"data":[]}), false).unwrap().is_empty());
    }

    #[test]
    fn catalog_cache_reads_legacy_and_versioned_entries_with_freshness() {
        let path = std::env::temp_dir().join(format!("az-catalog-cache-{}.json", uuid::Uuid::new_v4()));
        let value = serde_json::json!({
            "legacy": [{"id":"old/model"}],
            "fresh": {"fetchedAtUnix": unix_now(), "rows":[{"id":"new/model"}]}
        });
        std::fs::write(&path, serde_json::to_vec(&value).unwrap()).unwrap();
        let (legacy, legacy_stale) = read_catalog_cache(&path, "legacy").unwrap();
        assert_eq!(legacy.len(), 1);
        assert!(legacy_stale);
        let (fresh, fresh_stale) = read_catalog_cache(&path, "fresh").unwrap();
        assert_eq!(fresh[0]["id"], "new/model");
        assert!(!fresh_stale);
        let _ = std::fs::remove_file(path);
    }

    #[test]
    fn catalog_cache_rejects_oversized_files() {
        let path = std::env::temp_dir().join(format!("az-catalog-large-{}.json", uuid::Uuid::new_v4()));
        let file = std::fs::File::create(&path).unwrap();
        file.set_len(CATALOG_CACHE_MAX_BYTES + 1).unwrap();
        assert!(read_catalog_cache(&path, "missing").is_none());
        let _ = std::fs::remove_file(path);
    }

    #[test]
    fn catalog_cache_validity_accepts_bounded_legacy_and_versioned_entries() {
        let root = std::env::temp_dir().join(format!("az-catalog-validity-{}", uuid::Uuid::new_v4()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("catalog.json");

        std::fs::write(&path, serde_json::to_vec(&serde_json::json!({
            "legacy": [{"id":"old/model"}],
            "current": {"fetchedAtUnix": unix_now(), "rows":[{"id":"new/model"}]}
        })).unwrap()).unwrap();
        assert!(catalog_cache_file_is_valid(&path));

        std::fs::write(&path, br#"{"broken":{"rows":"not-an-array"}}"#).unwrap();
        assert!(!catalog_cache_file_is_valid(&path));

        let oversized_entry = serde_json::json!({"too_many":{"rows":vec![Value::Null; 201]}});
        std::fs::write(&path, serde_json::to_vec(&oversized_entry).unwrap()).unwrap();
        assert!(!catalog_cache_file_is_valid(&path));

        std::fs::write(&path, b"not-json").unwrap();
        assert!(!catalog_cache_file_is_valid(&path));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn catalog_cache_atomic_write_rotates_only_a_valid_previous_cache() {
        let root = std::env::temp_dir().join(format!("az-catalog-atomic-{}", uuid::Uuid::new_v4()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("catalog.json");
        let backup = path.with_extension("json.bak");
        let previous = serde_json::json!({
            "previous": {"fetchedAtUnix": unix_now(), "rows":[{"id":"previous/model"}]}
        });
        std::fs::write(&path, serde_json::to_vec(&previous).unwrap()).unwrap();

        write_catalog_cache(&path, "current", &[serde_json::json!({"id":"current/model"})]);

        let current: Value = serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
        let backed_up: Value = serde_json::from_slice(&std::fs::read(&backup).unwrap()).unwrap();
        assert_eq!(current["current"]["rows"][0]["id"], "current/model");
        assert_eq!(current["previous"]["rows"][0]["id"], "previous/model");
        assert_eq!(backed_up["previous"]["rows"][0]["id"], "previous/model");
        std::fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn catalog_cache_atomic_write_preserves_good_backup_when_primary_is_corrupt() {
        let root = std::env::temp_dir().join(format!("az-catalog-recovery-{}", uuid::Uuid::new_v4()));
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join("catalog.json");
        let backup = path.with_extension("json.bak");
        let known_good_backup = br#"{"safe":{"fetchedAtUnix":1700000000,"rows":[{"id":"keep/model"}]}}"#;
        std::fs::write(&path, b"{corrupt-primary").unwrap();
        std::fs::write(&backup, known_good_backup).unwrap();

        write_catalog_cache(&path, "current", &[serde_json::json!({"id":"current/model"})]);

        let current: Value = serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
        assert_eq!(current["current"]["rows"][0]["id"], "current/model");
        assert_eq!(std::fs::read(&backup).unwrap().as_slice(), &known_good_backup[..]);
        let corrupt_archives = std::fs::read_dir(&root).unwrap()
            .filter_map(Result::ok)
            .filter(|entry| entry.file_name().to_string_lossy().contains(".corrupt"))
            .count();
        assert_eq!(corrupt_archives, 1);
        std::fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn oversized_cache_is_replaced_with_a_bounded_valid_entry() {
        let path = std::env::temp_dir().join(format!("az-catalog-rewrite-{}.json", uuid::Uuid::new_v4()));
        let file = std::fs::File::create(&path).unwrap();
        file.set_len(CATALOG_CACHE_MAX_BYTES + 1).unwrap();
        write_catalog_cache(&path, "query", &[serde_json::json!({"id":"model/test"})]);
        let bytes = std::fs::read(&path).unwrap();
        assert!(bytes.len() as u64 <= CATALOG_CACHE_MAX_BYTES);
        let value: Value = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(value["query"]["rows"][0]["id"], "model/test");
        let _ = std::fs::remove_file(&path);
        let _ = std::fs::remove_file(path.with_extension("json.bak"));
    }
}
