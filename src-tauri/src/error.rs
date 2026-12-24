use serde::Serialize;

/// Stable error codes returned by Tauri commands. UI wording belongs to the
/// frontend locale catalog; this module deliberately carries no human text.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum AppErrorCode {
    InvalidInput,
    NotFound,
    Unsupported,
    PermissionDenied,
    ReadFailed,
    WriteFailed,
    CorruptData,
    NetworkUnavailable,
    Timeout,
    AlreadyRunning,
    ResourceExhausted,
    ScanLimitExceeded,
    RateLimited,
    DependencyMissing,
    ProcessFailed,
    UnsafePath,
    Unknown,
}

#[derive(Serialize)]
struct ErrorEnvelope {
    namespace: &'static str,
    version: u8,
    code: AppErrorCode,
    #[serde(skip_serializing_if = "Option::is_none")]
    detail: Option<String>,
}

/// Tauri command errors remain strings for backward compatibility, but new
/// callers can identify them through this versioned machine-readable envelope.
impl AppErrorCode {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::InvalidInput => "invalid_input",
            Self::NotFound => "not_found",
            Self::Unsupported => "unsupported",
            Self::PermissionDenied => "permission_denied",
            Self::ReadFailed => "read_failed",
            Self::WriteFailed => "write_failed",
            Self::CorruptData => "corrupt_data",
            Self::NetworkUnavailable => "network_unavailable",
            Self::Timeout => "timeout",
            Self::AlreadyRunning => "already_running",
            Self::ResourceExhausted => "resource_exhausted",
            Self::ScanLimitExceeded => "scan_limit_exceeded",
            Self::RateLimited => "rate_limited",
            Self::DependencyMissing => "dependency_missing",
            Self::ProcessFailed => "process_failed",
            Self::UnsafePath => "unsafe_path",
            Self::Unknown => "unknown",
        }
    }

    pub(crate) fn from_str(value: &str) -> Option<Self> {
        Some(match value {
            "invalid_input" => Self::InvalidInput,
            "not_found" => Self::NotFound,
            "unsupported" => Self::Unsupported,
            "permission_denied" => Self::PermissionDenied,
            "read_failed" => Self::ReadFailed,
            "write_failed" => Self::WriteFailed,
            "corrupt_data" => Self::CorruptData,
            "network_unavailable" => Self::NetworkUnavailable,
            "timeout" => Self::Timeout,
            "already_running" => Self::AlreadyRunning,
            "resource_exhausted" => Self::ResourceExhausted,
            "scan_limit_exceeded" => Self::ScanLimitExceeded,
            "rate_limited" => Self::RateLimited,
            "dependency_missing" => Self::DependencyMissing,
            "process_failed" => Self::ProcessFailed,
            "unsafe_path" => Self::UnsafePath,
            "unknown" => Self::Unknown,
            _ => return None,
        })
    }

    /// Best-effort mapping for legacy diagnostic text. The original sanitized
    /// message remains available in the diagnostic details; the UI uses this
    /// code for a safe localized headline.
    pub(crate) fn classify_message(message: &str) -> Self {
        let value = message.to_lowercase();
        if value.contains("asko protector") { return Self::UnsafePath; }
        if ["http 401", "http 403", "status 401", "status 403", "unauthorized", "forbidden", "не задана переменная среды с api-ключом", "переменная среды"].iter().any(|needle| value.contains(needle)) {
            return Self::PermissionDenied;
        }
        if [
            "http 404", "status 404", "file not found", "resource not found", "could not find",
            "could not be found", "unable to locate", "не удалось найти", "не удается найти",
            "не удаётся найти", "не удалось обнаружить", "не найден файл", "ресурс не найден",
            "профиль не найден", "модель не найдена", "модель не найден",
        ].iter().any(|needle| value.contains(needle)) {
            return Self::NotFound;
        }
        if ["http 429", "status 429", "rate limit", "quota exceeded", "превышена квота", "лимит запросов"].iter().any(|needle| value.contains(needle)) {
            return Self::RateLimited;
        }
        if ["http 408", "http 504", "status 408", "status 504", "gateway timeout"].iter().any(|needle| value.contains(needle)) {
            return Self::Timeout;
        }
        if ["http 502", "http 503", "status 502", "status 503", "bad gateway", "service unavailable"].iter().any(|needle| value.contains(needle)) {
            return Self::NetworkUnavailable;
        }
        if [
            "out of memory", "out_of_memory", "cuda_error_out_of_memory", "outofdevicememory",
            "resource exhausted", "cublas_status_alloc_failed", "cudamalloc failed",
            "allocation failed", "failed to allocate", "not enough memory", "insufficient memory",
            "недостаточно доступной памяти", "нехватк памяти", "не хватает видеопамяти",
            "недостаточно видеопамяти", "мало видеопамяти", "out of video memory",
            "insufficient vram", "превышает безопасный лимит",
        ].iter().any(|needle| value.contains(needle)) {
            return Self::ResourceExhausted;
        }
        if ["modulenotfounderror", "no module named", "importerror", "missing dependency", "не установлена библиотека", "не найден необходимый компонент", "отсутствует необходимый компонент", "отсутствует пакет python", "не найден пакет python"].iter().any(|needle| value.contains(needle)) {
            return Self::DependencyMissing;
        }
        if ["already running", "already in progress", "уже выполняется", "уже запущен"].iter().any(|needle| value.contains(needle)) {
            return Self::AlreadyRunning;
        }
        if ["timeout", "timed out", "время ожидания", "превышено время"].iter().any(|needle| value.contains(needle)) {
            return Self::Timeout;
        }
        if ["permission denied", "access is denied", "отказано в доступе", "нет разрешения", "доступ запрещён", "доступ запрещен"].iter().any(|needle| value.contains(needle)) {
            return Self::PermissionDenied;
        }
        if ["connection refused", "failed to connect", "network is unreachable", "не удалось подключиться", "не удалось связаться", "сетевая ошибка", "endpoint недоступ", "dns lookup failed"].iter().any(|needle| value.contains(needle)) {
            return Self::NetworkUnavailable;
        }
        if ["corrupt", "поврежд", "некорректный json", "invalid json", "не соответствует json", "не соответствует формату"].iter().any(|needle| value.contains(needle)) {
            return Self::CorruptData;
        }
        if ["unsupported", "не поддерживается", "не поддерживаем"].iter().any(|needle| value.contains(needle)) {
            return Self::Unsupported;
        }
        if ["multiple model", "ambiguous model", "incomplete shard", "missing shard", "набор файлов модели неполный", "смешаны части модели", "части разных моделей", "несколько отдельных каталогах", "несколько отдельных файлов моделей", "слишком много файлов весов", "слишком много файлов для безопасной проверки", "папка слишком велика для безопасной проверки", "укажите файл модели или папку одного набора весов"].iter().any(|needle| value.contains(needle)) {
            return Self::InvalidInput;
        }
        if ["not found", "does not exist", "no such file", "не найден", "не существует", "не обнаружен"].iter().any(|needle| value.contains(needle)) {
            return Self::NotFound;
        }
        if ["не удалось прочитать", "failed to read", "cannot read", "could not read"].iter().any(|needle| value.contains(needle)) {
            return Self::ReadFailed;
        }
        if ["не удалось записать", "не удалось сохранить", "failed to write", "failed to save", "cannot write"].iter().any(|needle| value.contains(needle)) {
            return Self::WriteFailed;
        }
        if ["worker", "process failed", "generation failed", "ошибка генерации", "генерация не подтверждена", "модель не вернула", "модель не вернул", "вернул пустой ответ", "вернул http", "процесс", "завершился с ошибкой", "не удалось запустить", "проверка endpoint"].iter().any(|needle| value.contains(needle)) {
            return Self::ProcessFailed;
        }
        if ["invalid", "неверн", "недопустим", "неправильн"].iter().any(|needle| value.contains(needle)) {
            return Self::InvalidInput;
        }
        Self::Unknown
    }
}

pub(crate) fn command_error(code: AppErrorCode) -> String {
    let envelope = ErrorEnvelope {
        namespace: "askozero.command-error",
        version: 1,
        code,
        detail: None,
    };
    let payload = serde_json::to_string(&envelope).unwrap_or_else(|_| {
        "{\"namespace\":\"askozero.command-error\",\"version\":1,\"code\":\"unknown\"}".to_string()
    });
    format!("ASKOZERO_ERROR:{payload}")
}

/// Include a bounded, credential-redacted technical diagnostic beside the stable
/// error code. This is reserved for explicit user actions that otherwise collapse
/// distinct failures into the same generic toast.
pub(crate) fn command_error_with_detail(code: AppErrorCode, detail: &str) -> String {
    let mut safe_detail = crate::qa_core::sanitize_diagnostic_message(detail);
    safe_detail = safe_detail.chars().take(600).collect();
    let envelope = ErrorEnvelope {
        namespace: "askozero.command-error",
        version: 1,
        code,
        detail: if safe_detail.trim().is_empty() { None } else { Some(safe_detail) },
    };
    let payload = serde_json::to_string(&envelope).unwrap_or_else(|_| {
        "{\"namespace\":\"askozero.command-error\",\"version\":1,\"code\":\"unknown\"}".to_string()
    });
    format!("ASKOZERO_ERROR:{payload}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn missing_python_components_are_classified_as_dependencies() {
        assert_eq!(AppErrorCode::classify_message("ModuleNotFoundError: No module named 'numpy'"), AppErrorCode::DependencyMissing);
        assert_eq!(AppErrorCode::classify_message("ImportError: missing dependency"), AppErrorCode::DependencyMissing);
        assert_eq!(AppErrorCode::classify_message("Отсутствует необходимый компонент или пакет Python"), AppErrorCode::DependencyMissing);
    }

    #[test]
    fn cuda_and_backend_allocation_failures_are_classified_as_resource_exhaustion() {
        for message in [
            "CUDA out of memory",
            "CUDA_ERROR_OUT_OF_MEMORY",
            "CUBLAS_STATUS_ALLOC_FAILED",
            "cudaMalloc failed: not enough memory",
            "Failed to allocate 4096 bytes",
            "Недостаточно видеопамяти для загрузки модели",
        ] {
            assert_eq!(AppErrorCode::classify_message(message), AppErrorCode::ResourceExhausted, "{message}");
        }
    }


    #[test]
    fn localized_missing_file_model_profile_and_resource_messages_are_not_found() {
        assert_eq!(
            AppErrorCode::classify_message("Не удалось найти запрошенный файл, модель, профиль или ресурс."),
            AppErrorCode::NotFound
        );
        assert_eq!(AppErrorCode::classify_message("Профиль не найден: local-profile"), AppErrorCode::NotFound);
        assert_eq!(AppErrorCode::classify_message("The requested model could not be found."), AppErrorCode::NotFound);
    }

    #[test]
    fn ambiguous_model_directories_and_incomplete_shards_are_invalid_input() {
        assert_eq!(AppErrorCode::classify_message("В выбранной папке найдены веса в нескольких отдельных каталогах. Укажите файл модели или папку одного набора весов."), AppErrorCode::InvalidInput);
        assert_eq!(AppErrorCode::classify_message("Набор файлов модели неполный или содержит повторяющиеся части."), AppErrorCode::InvalidInput);
        assert_eq!(AppErrorCode::classify_message("В папке смешаны части модели и отдельные файлы."), AppErrorCode::InvalidInput);
    }

    #[test]
    fn command_error_uses_stable_versioned_contract() {
        let error = command_error(AppErrorCode::NotFound);
        let payload = error.strip_prefix("ASKOZERO_ERROR:").expect("envelope marker");
        let value: serde_json::Value = serde_json::from_str(payload).expect("valid JSON envelope");
        assert_eq!(value["namespace"], "askozero.command-error");
        assert_eq!(value["version"], 1);
        assert_eq!(value["code"], "not_found");
    }

    #[test]
    fn detailed_command_error_redacts_secrets_and_bounds_diagnostics() {
        let error = command_error_with_detail(
            AppErrorCode::ProcessFailed,
            "Worker failed at C:/models/qwen.gguf; api_key=private-value; Authorization: Bearer private-token",
        );
        let payload = error.strip_prefix("ASKOZERO_ERROR:").expect("envelope marker");
        let value: serde_json::Value = serde_json::from_str(payload).expect("valid JSON envelope");
        let detail = value["detail"].as_str().expect("detail included");
        assert!(detail.contains("qwen.gguf"));
        assert!(!detail.contains("private-value"));
        assert!(!detail.contains("private-token"));
        let long = command_error_with_detail(AppErrorCode::ProcessFailed, &"x".repeat(2000));
        let payload = long.strip_prefix("ASKOZERO_ERROR:").expect("envelope marker");
        let value: serde_json::Value = serde_json::from_str(payload).expect("valid JSON envelope");
        assert_eq!(value["detail"].as_str().unwrap().chars().count(), 600);
    }

    #[test]
    fn command_error_contains_no_native_path_or_secret_detail() {
        let error = command_error(AppErrorCode::PermissionDenied);
        assert!(!error.contains("C:\\Users"));
        assert!(!error.contains("token"));
    }

    #[test]
    fn asko_protector_errors_use_the_stable_unsafe_path_code() {
        assert_eq!(AppErrorCode::from_str("unsafe_path"), Some(AppErrorCode::UnsafePath));
        assert_eq!(AppErrorCode::UnsafePath.as_str(), "unsafe_path");
        assert_eq!(AppErrorCode::classify_message("ASKO PROTECTOR stopped unsafe path"), AppErrorCode::UnsafePath);
    }

    #[test]
    fn worker_error_codes_round_trip_and_classify_memory_failures() {
        assert_eq!(AppErrorCode::from_str("resource_exhausted"), Some(AppErrorCode::ResourceExhausted));
        assert_eq!(AppErrorCode::from_str("scan_limit_exceeded"), Some(AppErrorCode::ScanLimitExceeded));
        assert_eq!(AppErrorCode::from_str("rate_limited"), Some(AppErrorCode::RateLimited));
        assert_eq!(AppErrorCode::classify_message("CUDA out of memory"), AppErrorCode::ResourceExhausted);
        assert_eq!(AppErrorCode::classify_message("No module named 'pypdf'"), AppErrorCode::DependencyMissing);
        assert_eq!(AppErrorCode::classify_message("Не удалось связаться с endpoint профиля при тестовой генерации"), AppErrorCode::NetworkUnavailable);
        assert_eq!(AppErrorCode::classify_message("Модель не вернула текстовый ответ. Генерация не подтверждена."), AppErrorCode::ProcessFailed);
        assert_eq!(AppErrorCode::classify_message("Endpoint профиля вернул HTTP 503 при тестовой генерации."), AppErrorCode::NetworkUnavailable);
        assert_eq!(AppErrorCode::classify_message("Endpoint профиля вернул HTTP 401 при тестовой генерации."), AppErrorCode::PermissionDenied);
        assert_eq!(AppErrorCode::classify_message("Endpoint профиля вернул HTTP 429 при тестовой генерации."), AppErrorCode::RateLimited);
        assert_eq!(AppErrorCode::classify_message("Endpoint профиля вернул HTTP 404 при тестовой генерации."), AppErrorCode::NotFound);
    }
}
