use serde::{Deserialize, Serialize};

fn default_context_length() -> u32 { 4096 }
fn default_compute_backend() -> String { "auto".into() }
fn default_image_vram_reserve_gb() -> f64 { 1.0 }
fn default_image_vram_budget_gb() -> f64 { 0.0 }
fn default_api_protocol() -> String { "auto".into() }
fn default_flash_attention() -> String { "auto".into() }
fn default_cache_type() -> String { "f16".into() }
fn default_load_mode() -> String { "auto".into() }
fn default_fit_mode() -> String { "auto".into() }
fn default_lora_adapter_scale() -> f64 { 1.0 }
fn default_kv_offload() -> bool { true }
fn default_server_auto_start() -> bool { true }
fn default_setup_completed() -> bool { true }

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct ModelProfile {
    pub id: String,
    pub name: String,
    pub provider_id: String,
    #[serde(default = "default_api_protocol")]
    pub api_protocol: String,
    pub base_url: String,
    #[serde(default)]
    pub model: String,
    #[serde(default)]
    pub server_path: String,
    #[serde(default)]
    pub model_path: String,
    #[serde(default = "default_context_length")]
    pub context_length: u32,
    /// Zero delegates thread selection to llama.cpp.
    #[serde(default)]
    pub threads: u32,
    #[serde(default)]
    pub threads_batch: u32,
    /// Zero delegates batch sizing to llama.cpp.
    #[serde(default)]
    pub batch_size: u32,
    #[serde(default)]
    pub ubatch_size: u32,
    #[serde(default)]
    pub gpu_layers: i32,
    #[serde(default)]
    pub compute_device: String,
    #[serde(default = "default_flash_attention")]
    pub flash_attention: String,
    #[serde(default = "default_cache_type")]
    pub kv_cache_type_k: String,
    #[serde(default = "default_cache_type")]
    pub kv_cache_type_v: String,
    #[serde(default = "default_load_mode")]
    pub load_mode: String,
    #[serde(default = "default_kv_offload")]
    pub kv_offload: bool,
    #[serde(default = "default_fit_mode")]
    pub fit_mode: String,
    #[serde(default)]
    pub cpu_moe: bool,
    #[serde(default)]
    pub cpu_moe_layers: u32,
    #[serde(default)]
    pub moe_cache_mib: u32,
    /// Optional llama.cpp-compatible GGUF LoRA adapter; empty disables it.
    #[serde(default)]
    pub lora_adapter_path: String,
    #[serde(default = "default_lora_adapter_scale")]
    pub lora_adapter_scale: f64,
    #[serde(default)]
    pub api_key_env: String,
    #[serde(default)]
    pub allow_insecure_http: bool,
    #[serde(default)]
    pub policy_note: String,
    #[serde(default)]
    pub enabled_for_synthesis: bool,
    #[serde(default)]
    pub enabled: bool,
    /// Whether a local managed llama-server may be started automatically by chat/discovery.
    #[serde(default = "default_server_auto_start")]
    pub server_auto_start: bool,
}

impl Default for ModelProfile {
    fn default() -> Self {
        Self {
            id: String::new(),
            name: String::new(),
            provider_id: "openai_compatible".into(),
            api_protocol: default_api_protocol(),
            base_url: String::new(),
            model: String::new(),
            server_path: String::new(),
            model_path: String::new(),
            context_length: default_context_length(),
            threads: 0,
            threads_batch: 0,
            batch_size: 0,
            ubatch_size: 0,
            gpu_layers: -1,
            compute_device: String::new(),
            flash_attention: default_flash_attention(),
            kv_cache_type_k: default_cache_type(),
            kv_cache_type_v: default_cache_type(),
            load_mode: default_load_mode(),
            kv_offload: default_kv_offload(),
            fit_mode: default_fit_mode(),
            cpu_moe: false,
            cpu_moe_layers: 0,
            moe_cache_mib: 0,
            lora_adapter_path: String::new(),
            lora_adapter_scale: default_lora_adapter_scale(),
            api_key_env: String::new(),
            allow_insecure_http: false,
            policy_note: String::new(),
            enabled_for_synthesis: false,
            enabled: true,
            server_auto_start: default_server_auto_start(),
        }
    }
}

fn default_training_gpu_memory_fraction() -> f64 { 0.8 }

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct TrainingSettings {
    pub base_model: String,
    pub method: String,
    #[serde(default = "default_optimizer")]
    pub optimizer: String,
    pub epochs: u32,
    pub max_seq_len: u32,
    pub batch_size: u32,
    pub grad_accum: u32,
    pub learning_rate: f64,
    pub min_samples: u32,
    pub val_ratio: f64,
    pub seed: u64,
    pub resume_checkpoint: String,
    pub cpu: bool,
    /// Empty keeps compatibility with the legacy `cpu` flag; otherwise auto, cpu or cuda:N.
    #[serde(default)]
    pub device: String,
    #[serde(default)]
    pub cpu_threads: u32,
    #[serde(default = "default_training_gpu_memory_fraction")]
    pub gpu_memory_fraction: f64,
    pub gradient_checkpointing: bool,
    pub pipeline_path: String,
    #[serde(default)]
    pub training_python: String,
    #[serde(default)]
    pub dataset_path: String,
    #[serde(default)]
    pub display_name: String,
}

impl Default for TrainingSettings {
    fn default() -> Self {
        Self {
            base_model: String::new(),
            method: "LoRA".into(),
            optimizer: "auto".into(),
            epochs: 2,
            max_seq_len: 2048,
            batch_size: 1,
            grad_accum: 4,
            learning_rate: 0.0002,
            min_samples: 50,
            val_ratio: 0.1,
            seed: 42,
            resume_checkpoint: String::new(),
            cpu: false,
            device: String::new(),
            cpu_threads: 0,
            gpu_memory_fraction: 0.8,
            gradient_checkpointing: true,
            pipeline_path: String::new(),
            training_python: String::new(),
            dataset_path: String::new(),
            display_name: String::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct ImageSettings {
    pub engine_path: String,
    pub model_path: String,
    #[serde(default)]
    pub clip_path: String,
    #[serde(default)]
    pub text_encoder_path: String,
    #[serde(default)]
    pub vae_path: String,
    pub output_dir: String,
    pub width: u32,
    pub height: u32,
    pub steps: u32,
    pub cfg_scale: f64,
    #[serde(default = "default_compute_backend")]
    pub compute_backend: String,
    /// Deprecated compatibility field. Compute selection is now backend-neutral.
    #[serde(default)]
    pub use_vulkan: bool,
    pub vae_tiling: bool,
    pub clip_on_cpu: bool,
    pub vae_on_cpu: bool,
    pub flash_attn: bool,
    pub cpu_threads: u32,
    /// Positive GiB budget for managed GPU allocations; 0 lets the engine decide.
    #[serde(default = "default_image_vram_budget_gb")]
    pub vram_budget_gb: f64,
    /// Legacy negative-budget reserve setting, preserved for config compatibility only.
    #[serde(default = "default_image_vram_reserve_gb")]
    pub vram_reserve_gb: f64,
    /// GiB budget for managed model-weight buffers in host RAM; 0 leaves it to the engine.
    #[serde(default)]
    pub ram_limit_gb: f64,
    pub negative_prompt: String,
}

impl Default for ImageSettings {
    fn default() -> Self {
        Self {
            engine_path: String::new(),
            model_path: String::new(),
            clip_path: String::new(),
            text_encoder_path: String::new(),
            vae_path: String::new(),
            output_dir: String::new(),
            width: 1024,
            height: 1024,
            steps: 4,
            cfg_scale: 1.0,
            compute_backend: default_compute_backend(),
            use_vulkan: false,
            vae_tiling: true,
            clip_on_cpu: true,
            vae_on_cpu: true,
            flash_attn: false,
            cpu_threads: 0,
            vram_budget_gb: default_image_vram_budget_gb(),
            vram_reserve_gb: default_image_vram_reserve_gb(),
            ram_limit_gb: 0.0,
            negative_prompt: String::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct VideoSettings {
    pub provider_id: String,
    pub base_url: String,
    #[serde(default)]
    pub engine_path: String,
    pub api_key_env: String,
    #[serde(default)]
    pub allow_insecure_http: bool,
    pub output_dir: String,
    pub workflow_generate_path: String,
    pub workflow_edit_path: String,
    pub workflow_reference_path: String,
    pub width: u32,
    pub height: u32,
    pub frames: u32,
    pub fps: u32,
    pub steps: u32,
    pub seed: i64,
    pub negative_prompt: String,
}

impl Default for VideoSettings {
    fn default() -> Self {
        Self {
            provider_id: "workflow_api".into(),
            base_url: String::new(),
            engine_path: String::new(),
            api_key_env: String::new(),
            allow_insecure_http: false,
            output_dir: String::new(),
            workflow_generate_path: String::new(),
            workflow_edit_path: String::new(),
            workflow_reference_path: String::new(),
            width: 832,
            height: 480,
            frames: 97,
            fps: 24,
            steps: 20,
            seed: 0,
            negative_prompt: String::new(),
        }
    }
}


#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct VoiceSettings {
    // Legacy field names are retained for config compatibility; the UI and
    // runtime treat them as user-selected generic STT/TTS executables.
    pub whisper_executable: String,
    pub whisper_model_path: String,
    #[serde(default)]
    pub recognition_arguments_json: String,
    pub language: String,
    pub threads: u32,
    #[serde(default)]
    pub piper_executable: String,
    #[serde(default)]
    pub piper_model_path: String,
    #[serde(default)]
    pub piper_speaker: String,
    #[serde(default)]
    pub synthesis_arguments_json: String,
    #[serde(default = "default_piper_length_scale")]
    pub piper_length_scale: f64,
}

impl Default for VoiceSettings {
    fn default() -> Self {
        Self {
            whisper_executable: String::new(),
            whisper_model_path: String::new(),
            recognition_arguments_json: String::new(),
            language: "auto".into(),
            threads: 6,
            piper_executable: String::new(),
            piper_model_path: String::new(),
            piper_speaker: String::new(),
            synthesis_arguments_json: String::new(),
            piper_length_scale: 1.0,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct AudioSettings {
    pub provider_id: String,
    pub base_url: String,
    pub workflow_path: String,
    pub output_dir: String,
    pub api_key_env: String,
    pub allow_insecure_http: bool,
    /// Optional model ID exposed by the selected ACE-Step server. Empty delegates to its default.
    #[serde(default)]
    pub model: String,
    /// Root of a separately installed ACE-Step checkout (not bundled).
    #[serde(default)]
    pub engine_root: String,
    /// Python interpreter from the ACE-Step environment.
    #[serde(default)]
    pub python_executable: String,
    /// Start a local ACE-Step API child when its loopback endpoint is unavailable.
    #[serde(default = "default_audio_auto_start")]
    pub auto_start: bool,
    /// Optional installed 5Hz language-model name or path used by ACE-Step.
    #[serde(default)]
    pub lm_model: String,
}

fn default_audio_auto_start() -> bool { true }

impl Default for AudioSettings {
    fn default() -> Self {
        Self { provider_id: "workflow_api".into(), base_url: String::new(), workflow_path: String::new(), output_dir: String::new(), api_key_env: String::new(), allow_insecure_http: false, model: String::new(), engine_root: String::new(), python_executable: String::new(), auto_start: true, lm_model: String::new() }
    }
}

fn default_piper_length_scale() -> f64 { 1.0 }
fn default_optimizer() -> String { "auto".into() }
fn default_context_management() -> bool { true }
fn default_context_window() -> u32 { 24 }
fn default_resource_mode() -> String { "automatic".into() }

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct AppConfig {
    #[serde(default = "default_context_management")]
    pub context_management_enabled: bool,
    #[serde(default = "default_context_window")]
    pub context_window_messages: u32,
    pub version: u32,
    #[serde(default = "default_setup_completed")]
    pub setup_completed: bool,
    pub profiles: Vec<ModelProfile>,
    pub model_scan_paths: Vec<String>,
    pub active_profile_id: String,
    pub synthesis_profile_ids: Vec<String>,
    pub synthesis_final_profile_id: String,
    pub workspace_dir: String,
    pub python_executable: String,
    pub theme: String,
    pub language: String,
    pub identity_mode: String,
    pub assistant_name: String,
    pub assistant_system_prompt: String,
    pub chat_tone: String,
    pub voice: VoiceSettings,
    pub training: TrainingSettings,
    pub image: ImageSettings,
    #[serde(default)]
    pub video: VideoSettings,
    #[serde(default)]
    pub audio: AudioSettings,
    #[serde(default)]
    pub training_data_directory: String,
    #[serde(default)]
    pub training_data_collect_chat: bool,
    #[serde(default)]
    pub training_data_collect_images: bool,
    #[serde(default)]
    pub training_data_collect_video: bool,
    #[serde(default)]
    pub training_data_collect_audio: bool,
    /// Legacy broad media consent kept for settings migration.
    #[serde(default)]
    pub training_data_collect_media: bool,
    #[serde(default = "default_resource_mode")]
    pub resource_mode: String,
}

fn default_app_theme_style() -> String {
    "dark-emerald".to_string()
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            version: 13,
            context_management_enabled: true,
            context_window_messages: 24,
            setup_completed: false,
            model_scan_paths: Vec::new(),
            active_profile_id: String::new(),
            synthesis_profile_ids: Vec::new(),
            synthesis_final_profile_id: String::new(),
            // Profiles are user-added/imported. No backend is auto-selected.
            profiles: Vec::new(),
            workspace_dir: String::new(),
            python_executable: "python".into(),
            theme: "dark-emerald".into(),
            language: "ru".into(),
            identity_mode: "askozero".into(),
            assistant_name: "ASKOZERO".into(),
            assistant_system_prompt: "Ты — универсальный ИИ-ассистент. Отвечай по существу запроса. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.".into(),
            chat_tone: "none".into(),
            voice: VoiceSettings::default(),
            training: TrainingSettings::default(),
            image: ImageSettings::default(),
            video: VideoSettings::default(),
            audio: AudioSettings::default(),
            training_data_directory: String::new(),
            training_data_collect_chat: false,
            training_data_collect_images: false,
            training_data_collect_video: false,
            training_data_collect_audio: false,
            training_data_collect_media: false,
            resource_mode: default_resource_mode(),
        }
    }
}

impl AppConfig {
    /// Migrate persisted settings while preserving valid user choices.
    pub fn migrate(mut self) -> Self {
        // Replace only the untouched built-in prompt from older versions.
        // User-customized system prompts are preserved byte-for-byte.
        const LEGACY_BUILTIN_PROMPT: &str = "Ты — универсальный ИИ-ассистент. Общайся естественно и дружелюбно, подстраивай стиль под пользователя. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.";
        const NEUTRAL_BUILTIN_PROMPT: &str = "Ты — универсальный ИИ-ассистент. Отвечай по существу запроса. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.";
        if self.assistant_system_prompt == LEGACY_BUILTIN_PROMPT {
            self.assistant_system_prompt = NEUTRAL_BUILTIN_PROMPT.into();
        }
        if self.version < 7 {
            if self.training_data_collect_media {
                self.training_data_collect_images = true;
                self.training_data_collect_video = true;
                self.training_data_collect_audio = true;
                self.training_data_collect_media = false;
            }
            self.version = 7;
        }
        if self.version < 8 {
            self.version = 8;
        }
        if self.version < 9 {
            // Bring persisted local-model profiles into the same supported
            // ranges as the UI, runtime evaluator and launch command.
            for profile in &mut self.profiles {
                profile.context_length = if profile.context_length == 0 {
                    default_context_length()
                } else {
                    profile.context_length.clamp(256, 262_144)
                };
                profile.gpu_layers = profile.gpu_layers.clamp(-1, 512);
                profile.threads = profile.threads.min(512);
                profile.threads_batch = profile.threads_batch.min(512);
                profile.batch_size = profile.batch_size.min(8192);
                profile.ubatch_size = profile.ubatch_size.min(8192);
                if profile.batch_size > 0 && profile.ubatch_size > profile.batch_size { profile.ubatch_size = profile.batch_size; }
                profile.cpu_moe_layers = profile.cpu_moe_layers.min(512);
                profile.moe_cache_mib = profile.moe_cache_mib.min(131_072);
                // The all-experts-on-CPU option takes precedence over the
                // per-layer count, matching the runtime launch semantics.
                if profile.cpu_moe && profile.cpu_moe_layers > 0 {
                    profile.cpu_moe_layers = 0;
                }
            }
            self.version = 9;
        }
        if self.version < 10 {
            // Replace the former implementation-specific adapter label with a
            // neutral protocol identifier; endpoints and workflow paths remain intact.
            if self.video.provider_id.eq_ignore_ascii_case("comfyui") { self.video.provider_id = "workflow_api".into(); }
            if self.audio.provider_id.eq_ignore_ascii_case("comfyui") { self.audio.provider_id = "workflow_api".into(); }
            self.version = 10;
        }
        if self.version < 11 {
            self.version = 11;
        }
        if self.version < 12 {
            // Resource polling was removed. Older monitorSections values are
            // ignored by serde and are not serialized into the new config.
            self.version = 12;
        }
        if self.version < 13 {
            // Preserve already-configured legacy speech executables while
            // moving their arguments into the generic, user-editable CLI
            // adapter contract. Fresh profiles remain completely unselected.
            if !self.voice.whisper_executable.trim().is_empty()
                && !self.voice.whisper_model_path.trim().is_empty()
                && self.voice.recognition_arguments_json.trim().is_empty()
            {
                self.voice.recognition_arguments_json = r#"["-m","{model}","-f","{input}","-otxt","-of","{outputPrefix}","-nt","-np","-t","{threads}","-l","{language}"]"#.into();
            }
            if !self.voice.piper_executable.trim().is_empty()
                && !self.voice.piper_model_path.trim().is_empty()
                && self.voice.synthesis_arguments_json.trim().is_empty()
            {
                self.voice.synthesis_arguments_json = r#"["--model","{model}","--output_file","{output}","--speaker","{speaker}","--length_scale","{speed}"]"#.into();
            }
            self.version = 13;
        }
        self
    }
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ModelInfo {
    pub id: String,
    pub name: String,
    pub provider_id: String,
    pub profile_id: String,
    pub details: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct JournalEntry {
    pub id: String,
    pub timestamp: String,
    pub task_id: String,
    pub task_type: String,
    pub level: String,
    pub status: String,
    pub message: String,
    /// Stable localized-error category; absent in historical journal records.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub error_code: Option<String>,
    /// Versioned worker message identifier; absent in historical records.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub message_key: Option<String>,
    /// Bounded numeric placeholders for localized worker messages.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub message_value_a: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub message_value_b: Option<u64>,
    pub progress: Option<f64>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AppSnapshot {
    pub config: AppConfig,
    pub journal: Vec<JournalEntry>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MigrationReport {
    pub source_dir: String,
    pub destination_dir: String,
    pub copied_files: Vec<String>,
    pub warnings: Vec<String>,
    #[serde(default)]
    pub warning_details: Vec<MigrationWarning>,
}

/// Stable migration warning contract for localization. Legacy `warnings` are
/// retained for older consumers and diagnostics; the UI renders these codes.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MigrationWarning {
    pub code: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub file_name: Option<String>,
}


#[cfg(test)]
mod first_run_config_tests {
    use super::AppConfig;

    #[test]
    fn fresh_config_requires_first_run_setup() {
        assert!(!AppConfig::default().setup_completed);
    }

    #[test]
    fn old_builtin_assistant_prompt_migrates_to_neutral_and_custom_prompt_is_preserved() {
        let mut old = AppConfig::default();
        old.assistant_system_prompt = "Ты — универсальный ИИ-ассистент. Общайся естественно и дружелюбно, подстраивай стиль под пользователя. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.".into();
        let migrated = old.migrate();
        assert!(!migrated.assistant_system_prompt.contains("дружелюбно"));

        let mut custom = AppConfig::default();
        custom.assistant_system_prompt = "Отвечай максимально кратко, используй таблицы.".into();
        let migrated_custom = custom.migrate();
        assert_eq!(migrated_custom.assistant_system_prompt, "Отвечай максимально кратко, используй таблицы.");
    }

    #[test]
    fn legacy_config_does_not_show_first_run_wizard() {
        let mut value = serde_json::to_value(AppConfig::default()).expect("serialize defaults");
        let _ = value.as_object_mut().expect("config object").remove("setupCompleted");
        let restored: AppConfig = serde_json::from_value(value).expect("deserialize legacy config");
        assert!(restored.setup_completed);
    }

    #[test]
    fn fresh_config_uses_current_schema_and_context_management() {
        let config = AppConfig::default();
        assert_eq!(config.version, 13);
        assert!(config.context_management_enabled);
        assert_eq!(config.context_window_messages, 24);
        assert!(config.audio.base_url.is_empty());
        assert!(config.voice.piper_executable.is_empty());
    }

    #[test]
    fn v12_migrates_configured_speech_components_to_generic_argument_templates() {
        let mut config = AppConfig::default();
        config.version = 12;
        config.voice.whisper_executable = "C:/tools/stt.exe".into();
        config.voice.whisper_model_path = "C:/models/stt.bin".into();
        config.voice.piper_executable = "C:/tools/tts.exe".into();
        config.voice.piper_model_path = "C:/models/tts.onnx".into();
        let migrated = config.migrate();
        assert_eq!(migrated.version, 13);
        assert!(migrated.voice.recognition_arguments_json.contains("{input}"));
        assert!(migrated.voice.synthesis_arguments_json.contains("{output}"));

        let fresh = AppConfig::default();
        assert!(fresh.voice.whisper_executable.is_empty());
        assert!(fresh.voice.piper_executable.is_empty());
        assert!(fresh.voice.recognition_arguments_json.is_empty());
        assert!(fresh.voice.synthesis_arguments_json.is_empty());
    }

    #[test]
    fn obsolete_monitor_sections_are_ignored_and_not_written_back() {
        let mut value = serde_json::to_value(AppConfig::default()).expect("serialize config");
        value.as_object_mut().expect("config object").insert(
            "monitorSections".into(), serde_json::json!(["chat", "models"]),
        );
        let restored: AppConfig = serde_json::from_value(value).expect("ignore legacy monitor field");
        let serialized = serde_json::to_value(restored).expect("serialize migrated config");
        assert!(serialized.get("monitorSections").is_none());
    }

    #[test]
    fn legacy_model_profiles_default_local_server_autostart_to_true() {
        let mut value = serde_json::to_value(super::ModelProfile::default()).expect("serialize profile");
        value.as_object_mut().expect("profile object").remove("serverAutoStart");
        let restored: super::ModelProfile = serde_json::from_value(value).expect("deserialize legacy profile");
        assert!(restored.server_auto_start);
    }

    #[test]
    fn new_model_profile_has_no_default_endpoint_and_uses_automatic_gpu_layers() {
        let profile = super::ModelProfile::default();
        assert!(profile.base_url.is_empty());
        assert!(profile.model.is_empty());
        assert_eq!(profile.gpu_layers, -1);
    }

    #[test]
    fn llama_runtime_defaults_are_conservative_and_backward_compatible() {
        let profile = super::ModelProfile::default();
        assert_eq!(profile.flash_attention, "auto");
        assert_eq!(profile.kv_cache_type_k, "f16");
        assert_eq!(profile.kv_cache_type_v, "f16");
        assert_eq!(profile.load_mode, "auto");
        assert!(profile.kv_offload);
        assert_eq!(profile.fit_mode, "auto");
        assert!(!profile.cpu_moe);
        assert_eq!(profile.cpu_moe_layers, 0);
    }

    #[test]
    fn v7_config_migrates_to_v12_without_changing_user_choices() {
        let mut config = AppConfig::default();
        config.version = 7;
        config.resource_mode = "balanced".into();
        let migrated = config.migrate();
        assert_eq!(migrated.version, 13);
        assert_eq!(migrated.resource_mode, "balanced");
    }

    #[test]
    fn v9_migrates_without_changing_model_adapter_choices() {
        let mut config = AppConfig::default();
        config.version = 9;
        config.video.provider_id = "comfyui".into();
        config.audio.provider_id = "comfyui".into();
        let migrated = config.migrate();
        assert_eq!(migrated.version, 13);
        assert_eq!(migrated.video.provider_id, "workflow_api");
        assert_eq!(migrated.audio.provider_id, "workflow_api");
    }

    #[test]
    fn v8_profiles_migrate_into_supported_runtime_ranges() {
        let mut config = AppConfig::default();
        config.version = 8;
        let mut profile = super::ModelProfile::default();
        profile.id = "legacy-profile".into();
        profile.context_length = 0;
        profile.gpu_layers = 900;
        profile.cpu_moe = true;
        profile.cpu_moe_layers = 700;
        profile.moe_cache_mib = 200_000;
        config.profiles.push(profile);

        let migrated = config.migrate();
        assert_eq!(migrated.version, 13);
        assert_eq!(migrated.profiles[0].context_length, 4096);
        assert_eq!(migrated.profiles[0].gpu_layers, 512);
        assert_eq!(migrated.profiles[0].cpu_moe_layers, 0);
        assert_eq!(migrated.profiles[0].moe_cache_mib, 131_072);
    }

    #[test]
    fn v8_profiles_preserve_auto_gpu_layers_and_valid_context() {
        let mut config = AppConfig::default();
        config.version = 8;
        let mut profile = super::ModelProfile::default();
        profile.id = "valid-profile".into();
        profile.context_length = 8192;
        profile.gpu_layers = -1;
        config.profiles.push(profile);

        let migrated = config.migrate();
        assert_eq!(migrated.profiles[0].context_length, 8192);
        assert_eq!(migrated.profiles[0].gpu_layers, -1);
    }

    #[test]
    fn old_config_defaults_new_dev5_fields() {
        let mut value = serde_json::to_value(AppConfig::default()).expect("serialize defaults");
        let object = value.as_object_mut().expect("config object");
        object.remove("monitorSections");
        object.remove("contextManagementEnabled");
        object.remove("contextWindowMessages");
        object.remove("audio");
        let voice = object.get_mut("voice").and_then(serde_json::Value::as_object_mut).expect("voice settings");
        voice.remove("piperExecutable");
        voice.remove("piperModelPath");
        voice.remove("piperSpeaker");
        voice.remove("piperLengthScale");
        let training = object.get_mut("training").and_then(serde_json::Value::as_object_mut).expect("training settings");
        training.remove("optimizer");
        let restored: AppConfig = serde_json::from_value(value).expect("deserialize legacy config");
        assert!(restored.context_management_enabled);
        assert_eq!(restored.context_window_messages, 24);
        assert!(restored.audio.base_url.is_empty());
        assert!(restored.voice.piper_executable.is_empty());
        assert_eq!(restored.voice.piper_length_scale, 1.0);
        assert_eq!(restored.training.optimizer, "auto");
    }

    #[test]
    fn fresh_config_does_not_preselect_a_training_model_or_endpoint() {
        let config = AppConfig::default();
        assert!(config.training.base_model.is_empty());
        assert!(config.profiles.is_empty());
        assert!(config.active_profile_id.is_empty());
        assert!(config.video.base_url.is_empty());
    }
    #[test]
    fn dev08_migrates_legacy_media_consent_to_independent_categories() {
        let mut config = AppConfig::default();
        config.version = 6;
        config.training_data_collect_media = true;
        let migrated = config.migrate();
        assert_eq!(migrated.version, 13);
        assert!(migrated.training_data_collect_images);
        assert!(migrated.training_data_collect_video);
        assert!(migrated.training_data_collect_audio);
        assert!(!migrated.training_data_collect_media);
    }

    #[test]
    fn legacy_config_defaults_dev6_training_and_resource_fields() {
        let mut value = serde_json::to_value(AppConfig::default()).expect("serialize defaults");
        let object = value.as_object_mut().expect("config object");
        object.remove("trainingDataDirectory");
        object.remove("trainingDataCollectChat");
        object.remove("trainingDataCollectMedia");
        object.remove("resourceMode");
        let training = object.get_mut("training").and_then(serde_json::Value::as_object_mut).expect("training settings");
        training.remove("displayName");
        let restored: AppConfig = serde_json::from_value(value).expect("deserialize legacy config");
        assert!(restored.training_data_directory.is_empty());
        assert!(!restored.training_data_collect_chat);
        assert!(!restored.training_data_collect_media);
        assert_eq!(restored.resource_mode, "automatic");
        assert!(restored.training.display_name.is_empty());
    }

}
