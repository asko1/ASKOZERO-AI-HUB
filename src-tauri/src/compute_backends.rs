//! Canonical, vendor-neutral compute backend identifiers shared by Tauri commands.
//!
//! This registry does not rank or infer a backend from the detected GPU vendor.
//! Each runtime adapter is responsible for proving that the selected engine can
//! actually use an explicitly requested backend. `auto` delegates to that engine.

const BACKEND_IDS: &[&str] = &[
    "cpu",
    "cuda",
    "rocm_hip",
    "vulkan",
    "directml",
    "opencl",
    "openvino",
    "sycl",
    "xpu",
    "metal",
];

pub(crate) fn normalize_backend_id(value: &str) -> Result<&'static str, String> {
    let normalized = value.trim().to_ascii_lowercase().replace('-', "_");
    let canonical = match normalized.as_str() {
        "" | "auto" | "default" | "automatic" | "engine_default" => "auto",
        "hip" | "rocm" | "amd_hip" | "rocm/hip" => "rocm_hip",
        "direct_ml" => "directml",
        "oneapi" => "sycl",
        "cpu" => "cpu",
        "cuda" => "cuda",
        "rocm_hip" => "rocm_hip",
        "vulkan" => "vulkan",
        "directml" => "directml",
        "opencl" => "opencl",
        "openvino" => "openvino",
        "sycl" => "sycl",
        "xpu" => "xpu",
        "metal" => "metal",
        _ => return Err(format!("Unknown compute backend '{normalized}'. Select Auto or a registered backend.")),
    };
    if canonical == "auto" || BACKEND_IDS.contains(&canonical) {
        Ok(canonical)
    } else {
        Err(format!("Unknown compute backend '{normalized}'. Select Auto or a registered backend."))
    }
}

#[cfg(test)]
mod tests {
    use super::normalize_backend_id;

    #[test]
    fn catalog_normalizes_aliases_without_preferring_a_vendor_or_api() {
        assert_eq!(normalize_backend_id("engine_default").unwrap(), "auto");
        assert_eq!(normalize_backend_id("rocm").unwrap(), "rocm_hip");
        assert_eq!(normalize_backend_id("HIP").unwrap(), "rocm_hip");
        assert_eq!(normalize_backend_id("direct_ml").unwrap(), "directml");
        assert_eq!(normalize_backend_id("Vulkan").unwrap(), "vulkan");
        assert_eq!(normalize_backend_id("CUDA").unwrap(), "cuda");
        assert_eq!(normalize_backend_id("XPU").unwrap(), "xpu");
    }

    #[test]
    fn unknown_backend_is_rejected_before_worker_launch() {
        assert!(normalize_backend_id("guess_gpu").is_err());
    }
}
