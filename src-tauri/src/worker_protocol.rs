use serde_json::Value;

pub const WORKER_PROTOCOL_NAMESPACE: &str = "askozero.worker";
pub const WORKER_PROTOCOL_VERSION: u64 = 1;
pub const WORKER_ERROR_NAMESPACE: &str = "askozero.worker-error";
pub const WORKER_ERROR_VERSION: u64 = 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WorkerLifecycleStatus {
    Starting,
    Ready,
    Busy,
    Error,
    Stopped,
}

impl WorkerLifecycleStatus {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Starting => "starting",
            Self::Ready => "ready",
            Self::Busy => "busy",
            Self::Error => "error",
            Self::Stopped => "stopped",
        }
    }

    pub fn parse(value: &str) -> Option<Self> {
        Some(match value {
            "starting" => Self::Starting,
            "ready" => Self::Ready,
            "busy" => Self::Busy,
            "error" => Self::Error,
            "stopped" => Self::Stopped,
            _ => return None,
        })
    }
}

pub fn is_v1_envelope(value: &Value, expected_request_id: Option<&str>) -> bool {
    if value.get("protocolNamespace").and_then(Value::as_str) != Some(WORKER_PROTOCOL_NAMESPACE)
        || value.get("protocolVersion").and_then(Value::as_u64) != Some(WORKER_PROTOCOL_VERSION)
        || value.get("workerId").and_then(Value::as_str).is_none_or(str::is_empty)
        || value.get("requestId").and_then(Value::as_str).is_none_or(str::is_empty)
        || value.get("timestampMs").and_then(Value::as_u64).is_none()
        || value.get("type").and_then(Value::as_str).is_none_or(str::is_empty)
    {
        return false;
    }
    expected_request_id.is_none_or(|expected| value.get("requestId").and_then(Value::as_str) == Some(expected))
}

pub fn status_from_envelope(value: &Value) -> Option<WorkerLifecycleStatus> {
    if !is_v1_envelope(value, None) || value.get("type").and_then(Value::as_str) != Some("worker_status") {
        return None;
    }
    value.get("status").and_then(Value::as_str).and_then(WorkerLifecycleStatus::parse)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn message() -> Value {
        serde_json::json!({
            "protocolNamespace": WORKER_PROTOCOL_NAMESPACE,
            "protocolVersion": WORKER_PROTOCOL_VERSION,
            "requestId": "request-1",
            "workerId": "worker-1",
            "timestampMs": 123,
            "type": "worker_status",
            "status": "ready"
        })
    }

    #[test]
    fn accepts_v1_envelope_and_matching_request_id() {
        let value = message();
        assert!(is_v1_envelope(&value, Some("request-1")));
        assert!(!is_v1_envelope(&value, Some("another-request")));
    }

    #[test]
    fn rejects_missing_or_future_protocol_envelopes() {
        let mut value = message();
        value["protocolVersion"] = Value::from(2);
        assert!(!is_v1_envelope(&value, None));
        value["protocolVersion"] = Value::from(1);
        value.as_object_mut().unwrap().remove("workerId");
        assert!(!is_v1_envelope(&value, None));
    }

    #[test]
    fn parses_only_known_worker_lifecycle_states() {
        let mut value = message();
        assert_eq!(status_from_envelope(&value), Some(WorkerLifecycleStatus::Ready));
        value["status"] = Value::from("unknown");
        assert_eq!(status_from_envelope(&value), None);
    }
}
