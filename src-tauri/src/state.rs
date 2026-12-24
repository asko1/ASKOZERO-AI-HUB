use crate::{config::{AppConfig, JournalEntry}, qa_core::QaEvent};
use std::{collections::{HashMap, HashSet}, sync::Arc};
use tokio::sync::{oneshot, Mutex, RwLock};

pub struct ProcessControl {
    pub cancel: oneshot::Sender<()>,
    pub pid: Option<u32>,
    /// Keeps the Windows Job Object alive for this Worker and its descendants.
    #[cfg(windows)]
    pub process_tree: Option<Arc<crate::process_tree::ProcessTreeGuard>>,
}

#[derive(Default)]
pub struct AppState {
    pub managed_llama_servers: Arc<Mutex<HashMap<String, tokio::process::Child>>>,
    /// Opt-in, single-instance telemetry worker. It runs only while the Monitoring tab is open.
    pub system_monitor_worker: Arc<Mutex<Option<tokio::process::Child>>>,
    /// Profiles for which this app has created the local llama-server process.
    /// Kept after an unexpected exit so recovery can distinguish it from an external endpoint.
    pub managed_llama_profile_ids: Arc<Mutex<HashSet<String>>>,
    /// Profiles whose ASKOZERO-managed llama-server was stopped after an inference OOM.
    /// Automatic relaunch is blocked until the user explicitly starts the server again.
    pub oom_suspended_profiles: Arc<Mutex<HashSet<String>>>,
    pub config: Arc<RwLock<AppConfig>>,
    pub config_save_lock: Arc<Mutex<()>>,
    pub chat_history_save_lock: Arc<Mutex<()>>,
    pub cancel_tokens: Arc<Mutex<HashMap<String, ProcessControl>>>,
    pub chat_cancel_tokens: Arc<Mutex<HashMap<String, oneshot::Sender<()>>>>,
    pub journal_cache: Arc<Mutex<Vec<JournalEntry>>>,
    pub qa_events: Arc<Mutex<Vec<QaEvent>>>,
    pub observed_external_endpoints: Arc<Mutex<HashSet<String>>>,
    pub watched_managed_servers: Arc<Mutex<HashSet<String>>>,
}
